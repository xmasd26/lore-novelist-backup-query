# Novelist Backup Query — AI Agent Skill

把 Novelist 寫作 app 的備份檔（`.nov`）匯入成可查詢的卡片庫，
讓 AI 先查你的設定與章節、查不到再聯想。關鍵字搜尋列出所有命中
卡片／章節與含關鍵字的片段；標記與 AI 補充是原文外的一層，
可匯出成獨立檔，在不同 AI 工具之間沿用。

> English summary: An Agent Skills–compatible skill that imports a
> Novelist app backup (`.nov`), searches plot cards and chapters by
> keyword, and keeps annotations/supplements in a portable,
> deterministic JSON layer. Python 3 standard library only; no
> database. Unofficial; not affiliated with Novelist.

## 這是什麼

- **一本書一套**：一個專案一個 library 檔，資料不混。
- **三區來源自訂**：plot（元素卡）／write（場景正文）／
  organize（章節結構）各取哪些、叫什麼分類名、怎麼關聯，
  全部在設定檔決定，沒有寫死的分類規則。
- **查詢行為**：全文關鍵字搜尋，只顯示命中卡片，未命中分類
  顯示 0 筆；附單檔 HTML 檢視器（分類列橫向捲動、命中分類
  填底色加筆數、卡片展開看全文、上下篇跳相鄰篇）。
- **原始與補充分層**：AI 補充與使用者標記存在獨立的
  annotations 檔，檢視器中以不同底色標示，不混進原文。
- **增量匯入**：指紋比對，只處理新增／更正，保留既有標記
  與手動歸位。空殼章節跳過；排除標記字樣由使用者自訂。
- **重複處理四選一**：二取一（pick-first／pick-last）、
  二者合併（merge）、最新者刷為定稿（latest）、
  二者並存（keep-both，可並存不同分類）。
- **跨 AI 交換格式**：穩定 id、指紋、時間戳、衝突規則與
  正規化匯出寫成公開規格（`novelist-backup-query/references/exchange-format.md`）。
  無相異處時匯出檔逐位元組相同。

## 快速開始

需求：Python 3（標準函式庫即可，無需安裝套件）。

```bash
cd novelist-backup-query
# 用虛構範例驗證工具可用
python3 scripts/novelist_query.py import assets/example.nov \
  --config assets/example-config.json --out library.json
python3 scripts/novelist_query.py search library.json 銅鑰匙
python3 scripts/novelist_query.py viewer library.json --out viewer.html
```

換成自己的備份：把 `assets/example.nov` 換成你的 `.nov`，
設定檔照 `references/configuration.md` 改成你的分類方式。
更新備份時加 `--existing library.json` 做增量比對。

作為 AI agent skill 使用：

1. 在 GitHub 頁面點綠色 **Code** 按鈕 → **Download ZIP**，
   解壓縮。裡面要用的就是 **`novelist-backup-query/`**
   這個資料夾（`SKILL.md`、`scripts/`、`references/`、
   `assets/` 都在裡面，不要只拿單一檔案）。
2. 把整個 `novelist-backup-query/` 資料夾放進你的 AI 工具的
   skills 目錄，各平台位置見下表。例如 Claude Code 放
   `~/.claude/skills/novelist-backup-query/`，OpenCode 放
   `~/.config/opencode/skills/novelist-backup-query/`。
3. 用 Muse 的話不用自己找目錄：把這個 repo 的連結貼給你的
   Muse，說「幫我安裝這個 Skill」，它會把資料夾放進它自己
   工作區的 `~/workspace/custom-skills/novelist-backup-query/`
   （`SKILL.md` 與 `skill.yaml` 都要保留）。手機、平板上
   直接這樣講就可以，不用搬檔案。
4. 之後把你的 `.nov` 備份交給 AI（本機型工具給路徑、
   雲端型上傳附件，限制見下表），AI 會依 `SKILL.md` 的流程
   先查備份再回答。

## 平台相容性（官方文件查證，2027-01-01）

下表依各平台**官方文件**整理，**尚未逐平台實測**；
「文件支援」不等於保證在你的帳號可用。實測後會更新此表。

| 平台 | Skill 入口 | 腳本 | 讀 .nov | 狀態 |
|---|---|---|---|---|
| Muse | 把 repo 連結貼給 Muse 說「幫我安裝」，它放進自己工作區 `~/workspace/custom-skills/` | Muse 工作區執行 | 上傳備份或由 Muse 讀取 | 作者本人使用中 |
| Claude Code | `~/.claude/skills/` 或專案 `.claude/skills/` | 本機執行（權限提示） | 本機路徑可讀，建議放專案目錄 | 文件支援，未實測 |
| OpenAI Codex | `.agents/skills/` 或 `$HOME/.agents/skills/` | 本機執行（sandbox） | 放 workspace 內最明確 | 文件支援，未實測 |
| ChatGPT 本體 | 官方只列 Business／Enterprise／Healthcare／Edu | 官方未明寫執行環境 | `.nov` 未列為支援格式 | 個人方案未見官方支援 |
| Gemini app | web 上傳 SKILL.md／資料夾／zip（100 MB／100 檔）；手機 app 可用、不可匯入 | .py／.sh／.js，無網路 | 附件上傳，`.nov` 未列支援 | 文件支援，未實測 |
| Gemini CLI | `~/.gemini/skills/` 等本機目錄 | 本機執行（需核准） | 本機路徑可讀 | 文件支援，未實測；未付費層已轉 Antigravity CLI，其相容性未查 |
| Copilot 個人版 | 查不到官方 skill 入口 | — | 附件清單無 `.nov` | 未見官方支援／待查 |
| Microsoft 365 Copilot Chat | 上傳 SKILL.md／zip，限 Premium | 沙箱執行，無網路、不可裝套件 | 上傳／雲端檔，`.nov` 未列支援、本機路徑不支援 | 文件支援，待實測 |
| GitHub Copilot | `.github/skills/` 等本機目錄 | 本機執行（權限確認） | 本機路徑可讀 | 文件支援，未實測 |
| OpenCode | `~/.config/opencode/skills/` 等或 HTTP catalog | 經 bash 工具執行 | 本機路徑可讀 | 文件支援，未實測 |

注意：

- 雲端入口（Gemini app、Copilot、ChatGPT）的附件支援清單
  都沒有 `.nov`。把副檔名改成 `.json`／`.txt` 再上傳是
  可能的繞法，但**未驗證**，不保證可用。
- 本機型工具（Claude Code、Codex、OpenCode、GitHub Copilot、
  Gemini CLI）以路徑讀檔，不受附件清單限制。
- 本工具只用 Python 標準函式庫，沙箱型平台不需安裝套件；
  但沙箱是否有 Python 3 仍屬各平台環境，未逐一實測。

官方文件來源（2027-01-01 查證，各平台可能更新，
以官方文件現行內容為準）：

- [Agent Skills 規格](https://agentskills.io/specification)
- [Claude Code Skills](https://code.claude.com/docs/en/skills)
- [OpenAI：Build skills](https://developers.openai.com/plugins/build/skills)
- [Gemini CLI：Creating skills](https://geminicli.com/docs/cli/creating-skills)
- [Microsoft 365 Copilot Chat Skills](https://learn.microsoft.com/en-us/plugins/build-copilot-chat-skills)
- [GitHub Copilot：Adding agent skills](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-skills)
- [OpenCode Skills](https://opencode.ai/docs/skills)
- ChatGPT 本體、Gemini app、Copilot 個人版的入口與限制
  依各官方說明中心（help.openai.com、support.google.com/gemini）
  當日內容整理，未逐平台實測。

## 關於 .nov 格式

Novelist 官方未公開備份檔格式規格。本工具的解析來自實際備份檔的
結構觀察，可能隨 app 版本改變而失效；遇到解析失敗請附上
（去除內容後的）結構資訊回報。本工具與 Novelist 及其開發者無關。

## 資料與隱私

- 工具不含任何資料庫與範例以外的內容；`assets/example.nov`
  是完全虛構的範例專案。
- 你的備份只在本機處理。把備份交給雲端 AI 前，請自行評估
  該平台的資料政策。

## 測試

```bash
python3 -m unittest discover -s tests -v
```

涵蓋：匯入分類正確、排除標記與空殼跳過、關聯建立、
搜尋計數與片段、上下篇、增量比對、重複四策略、
標記匯出再匯入逐位元組一致、合併衝突規則、手動歸位、
檢視器補充分層。

## 製作與聲明

- 由作者設計規格並指導，程式碼由 Muse 實作生成，作者驗收。
- 本工具為非官方工具，與 Novelist 及其開發者無關，
  未經 Novelist 背書或授權。

## 授權

PolyForm Noncommercial License 1.0.0：免費使用、修改與分享，
但**不可用於商業用途、不可以拿去賣錢**；散布時須保留
版權與授權聲明。全文見 [LICENSE](LICENSE)。
