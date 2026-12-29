"""美國眾議員買賣股票通知

每次執行會去美國眾議院官方網站看有沒有新的股票交易申報,
有的話整理成中文,用 Telegram 傳給你。

  python watch.py                看有沒有新申報(第一次會先記住現有的,傳一則測試)
  python watch.py --who Pelosi   查某個人今年最近幾份申報

環境變數
  TELEGRAM_BOT_TOKEN、TELEGRAM_CHAT_ID   要傳到手機才需要
  FOLLOW                                 只追這些人,用逗號隔開,例如 Pelosi,Fields;不填就全部通知
"""
import argparse
import datetime as dt
import io
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from concurrent.futures import ThreadPoolExecutor

import pypdf

BASE = "https://disclosures-clerk.house.gov/public_disc/"
SEEN = "seen.json"
OWNER = {"SP": "配偶", "JT": "共同持有", "DC": "子女"}
SIDE = {"P": "買進", "S": "賣出", "E": "交換"}
ICON = {"P": "🟢", "S": "🔴", "E": "🔁"}
KIND = {"ST": "股票", "OP": "選擇權"}
DATE = r"(\d\d/\d\d/\d{4})"
ROW = re.compile(
    r"([^$\[\]]{2,140}?)(?:\(([A-Z][A-Z.\-/]{0,6})\) )?(?:\[([A-Z]{2})\] ?)?"
    r"\b(P|S|E)( \(partial\))? " + DATE + " " + DATE +
    r" (\$[\d,]+)(?: -)?(?: ([^$]{0,110}?))?(?: ?(\$[\d,]+))?(?= |$)"
)


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return urllib.request.urlopen(req, timeout=60).read()


def index(year):
    """官方網站的申報清單,只留股票交易申報(PTR),新的在前面"""
    try:
        z = zipfile.ZipFile(io.BytesIO(get(f"{BASE}financial-pdfs/{year}FD.zip")))
    except urllib.error.HTTPError as e:
        if e.code == 404:  # 剛跨年,新一年的檔案還沒出來
            return []
        raise
    name = next(n for n in z.namelist() if n.endswith(".xml"))
    rows = []
    for m in ET.fromstring(z.read(name)):
        q = {c.tag: (c.text or "").strip() for c in m}
        if q.get("FilingType") == "P" and q.get("FilingDate"):
            rows.append({
                "id": q["DocID"], "name": f"{q['First']} {q['Last']}", "state": q["StateDst"][:2], "year": year,
                "date": dt.datetime.strptime(q["FilingDate"], "%m/%d/%Y").date(),
            })
    return sorted(rows, key=lambda q: q["date"], reverse=True)


def filings():
    today = dt.date.today()
    rows = index(today.year)
    if today.month <= 2 or not rows:  # 年初還會有人補交去年的
        rows += index(today.year - 1)
    return rows


def link(q):
    return f"{BASE}ptr-pdfs/{q['year']}/{q['id']}.pdf"


def parse(text):
    t = re.sub(r"\s+", " ", text.replace("\x00", ""))
    t = re.sub(r"^.*?Gains > \$200\?", " ", t, count=1)
    t = re.sub(r"Filing ID #\d+|ID Owner Asset Transaction Type Date Notification Date Amount Cap\. Gains > \$200\?", " ", t)
    t = re.sub(r"\s+", " ", t)
    out = []
    for m in ROW.finditer(t):
        asset, ticker, kind, side, partial, day, _, low, mid, high = m.groups()
        mid = mid or ""
        late = re.search(r"\(([A-Z][A-Z.\-/]{0,6})\) ?(?:\[([A-Z]{2})\])?", mid)
        if late and not ticker:  # 代號被排到金額後面
            ticker, kind = late[1], late[2] or kind
        own = re.findall(r"(?:^|\s)(SP|JT|DC) ", asset)
        out.append({
            "owner": OWNER.get(own[-1] if own else "", "本人"), "ticker": ticker or "", "kind": KIND.get(kind, kind or ""),
            "side": side, "partial": bool(partial), "date": dt.datetime.strptime(day, "%m/%d/%Y").date(),
            "low": int(low[1:].replace(",", "")), "high": int(high[1:].replace(",", "")) if high else 0,
        })
    return out


def load(q):
    """回傳 (申報, 每一筆買賣);讀不到就回傳 None"""
    try:
        pages = pypdf.PdfReader(io.BytesIO(get(link(q)))).pages
        text = "\n".join(p.extract_text() or "" for p in pages)
    except Exception as e:  # 單一份壞掉不要影響其他份
        print("讀取失敗", q["name"], q["id"], type(e).__name__)
        return q, None
    return q, (parse(text) or None)


def wan(v):
    return f"{v / 1e4:,.1f}".replace(".0", "") + " 萬" if v >= 1e4 else f"{v:,}"


def message(q, rows, top=6):
    head = f"🔔 眾議員 {q['name']}({q['state']})有新申報\n申報日 {q['date']:%m/%d}"
    if rows is None:
        return f"{head}\n這份程式讀不到內容(可能是掃描檔),請直接看原始文件:\n{link(q)}"
    rows = sorted((r for r in rows if r["ticker"]), key=lambda r: -r["high"])
    if not rows:
        return ""
    lines = [head]
    for r in rows[:top]:
        part = "(部分)" if r["partial"] else ""
        money = f"{wan(r['low'])}–{wan(r['high'])}美元" if r["high"] else f"{wan(r['low'])}美元"
        lines.append(f"{ICON[r['side']]} {SIDE[r['side']]}{part} {r['ticker']} {r['kind']}｜{money}｜"
                     f"{r['date']:%m/%d} 成交,{(q['date'] - r['date']).days} 天前｜{r['owner']}")
    if len(rows) > top:
        lines.append(f"…另外還有 {len(rows) - top} 筆")
    return "\n".join(lines + ["原始文件:" + link(q)])


def send(text):
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip(), os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    print(text, "\n")
    if not (token and chat):
        return
    data = urllib.parse.urlencode({"chat_id": chat, "text": text, "disable_web_page_preview": "true"}).encode()
    try:
        urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", data, timeout=30).read()
    except urllib.error.HTTPError as e:  # 不印網址,裡面有 token
        why = {400: "TELEGRAM_CHAT_ID 不對,或還沒對機器人按「開始」", 401: "TELEGRAM_BOT_TOKEN 不對",
               403: "還沒對機器人按「開始」", 404: "TELEGRAM_BOT_TOKEN 不對"}.get(e.code, "")
        sys.exit(f"Telegram 傳送失敗({e.code}){why}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--who", default="", help="查某個人,例如 Pelosi")
    who = ap.parse_args().who.strip().lower()
    all_rows = filings()
    if not all_rows:
        sys.exit("官方網站沒有回傳資料,晚點再試")

    if who:
        hit = [q for q in all_rows if who in q["name"].lower()][:5]
        if not hit:
            return send(f"找不到「{who}」今年的申報,試試看只打英文姓氏,例如 Pelosi")
        with ThreadPoolExecutor(4) as ex:
            for q, rows in ex.map(load, hit):
                if text := message(q, rows):
                    send(text)
        return

    follow = [f.strip().lower() for f in os.environ.get("FOLLOW", "").split(",") if f.strip()]
    mine = [q for q in all_rows if not follow or any(f in q["name"].lower() for f in follow)]
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    old = None
    if os.path.exists(SEEN):
        with open(SEEN, encoding="utf8") as f:
            saved = json.load(f)
        if saved["repo"] == repo:  # 從別人那裡複製來的紀錄不算,當成第一次
            old = saved["ids"]
    if old is None:
        send(f"設定好了!目前記住 {len(all_rows)} 份申報,之後有新的才會通知你。\n下面是最新的一份,給你看長什麼樣子:")
        for q in mine[:10]:
            if text := message(*load(q)):
                send(text)
                break
    else:
        known = set(old)
        new = [q for q in mine if q["id"] not in known][:20]
        print(f"目前 {len(all_rows)} 份,新的 {len(new)} 份")
        with ThreadPoolExecutor(4) as ex:
            for q, rows in ex.map(load, reversed(new)):
                if text := message(q, rows):
                    send(text)
        if not new and os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch":
            send("目前沒有新的申報,程式正常運作中。")  # 自己按執行的時候才說
    ids = sorted({q["id"] for q in all_rows} | set(old or []))
    with open(SEEN, "w", encoding="utf8") as f:
        json.dump({"repo": repo, "ids": ids}, f, indent=0)


if __name__ == "__main__":
    main()
