# 美國議員買股票,手機跳通知

美國眾議員買賣股票要公開申報。這個小程式大約每三小時去眾議院官方網站看一次,有新的就整理成中文,用 Telegram 傳給你。跑在 GitHub 上,電腦關著也沒關係。

## 設定
1. 按右上角 **Fork**,複製一份到自己的帳號
2. 在 Telegram 找 @BotFather,傳 `/newbot` 開一個機器人,拿到 token;再打開你的機器人按「開始」
3. 到自己這份的 Settings → Secrets and variables → Actions,新增 `TELEGRAM_BOT_TOKEN` 和 `TELEGRAM_CHAT_ID`
4. 到 Actions,啟用「議員買股通知」,按一次 Run workflow,手機收到「設定好了」就完成

只想追某幾個人:同一頁切到 Variables,新增 `FOLLOW`,例如 `Pelosi,Fields`。
想查某個人:按 Run workflow 時,在欄位打英文姓氏。

### 不知道查誰?
| 查的時候打 | 誰 |
|---|---|
| `Pelosi` | 裴洛西,最有名,單筆金額最大(今年都是先生的交易) |
| `Moskowitz` | 什麼都買一點 |
| `Gottheimer` | 金額大,常買微軟 |
| `Cisneros` | 買賣最頻繁的其中一位 |
| `Hern` | 今年幾乎都在賣 |
| `Fields` | 大多買大型科技股 |

依 2026 年的申報挑的,不代表他們買的比較會漲。

## 先知道
- 只有眾議院,沒有參議院。
- 議員最晚可以在買賣後 45 天才申報,收到通知時已經不是即時價格。
- 金額是申報的範圍,不是確切數字。有些申報是掃描檔,程式讀不到,會附上原始文件連結。
- 資料來自 [美國眾議院書記官網站](https://disclosures-clerk.house.gov/FinancialDisclosure)。美國法律(5 U.S.C. § 13107)限制這些申報不能用在商業用途、信用評等或募款,請自己看新聞、做研究用。
- 只是整理公開資料,可能有錯,不是投資建議。
