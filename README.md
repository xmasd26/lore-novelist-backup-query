# Novelist Backup Query — AI Agent Skill

把 Novelist 寫作 app 的備份檔（.nov）匯入成可查詢的卡片庫。安裝成功之後，當 AI 輔助使用者寫作時，它會先用這個 Skill 查詢世界背景、人物設定與前文劇情，再開始生成文章，使用者不必重複交代背景設定或前情提要。

使用者可輸入關鍵字讓 AI 搜尋，AI 列出所有命中卡片／章節與含關鍵字的片段，在對話中回報結果。

安裝本 Skill 可由 AI 進行額外的標記與補充，不影響備份檔原文，可匯出成獨立檔，在不同 AI 工具之間沿用。需要離線查詢時，可產出單檔 HTML 離線版，或打包成 Android APK 安裝檔（iOS 不適用）。

> An agent skill that imports a Novelist app backup (.nov), searches plot cards and chapters by keyword, and keeps annotations and supplements in a portable JSON layer. This is an unofficial skill, not affiliated with Novelist.

## 一、AI 輔助寫作

- **一本書一套**：一個專案一個 library 檔，資料不混。
- **三區來源自訂**：plot（元素卡）／write（場景正文）／organize（章節結構）各取哪些、叫什麼分類名、怎麼關聯，全部在設定檔決定，沒有寫死的分類規則。
- **查詢行為**：全文關鍵字搜尋，只顯示命中卡片，未命中分類顯示 0 筆；結果在對話中回報，本 Skill 沒有操作介面。
- **原始與補充分層**：AI 補充與使用者標記存在獨立的 annotations 檔，以不同底色標示，不混進原文。
- **增量匯入**：指紋比對，只處理新增／更正，保留既有標記與手動歸位。空殼章節跳過；排除標記字樣由使用者自訂。
- **重複處理四選一**：二取一（pick-first／pick-last）、二者合併（merge）、最新者刷為定稿（latest）、二者並存（keep-both，可並存不同分類）。
- **跨 AI 交換格式**：穩定 id、指紋、時間戳、衝突規則與正規化匯出寫成公開規格（`novelist-backup-query/references/exchange-format.md`）。無相異處時匯出檔逐位元組相同。

## 二、離線查詢

需要沒有 AI 時也能查，可產出離線版：

- **單檔 HTML**：關鍵字搜尋與命中片段標示、分類列橫向捲動、命中分類填底色加筆數、卡片展開看全文、上下篇跳相鄰篇、補充層分色。分類名稱在 AI 這層先定好，設定內嵌進檔案。
- **自行更新**：離線版內建匯入新備份，使用者在瀏覽器端匯入新的 .nov 即可更新資料，存裝置本機，不必回 AI 重產；標記與補充保留。
- **標記／補充包**：離線版可匯入與匯出標記／補充包，格式與 AI 層相同。
- **Android APK**：可把離線版打包成 Android APK 安裝檔（iOS 不適用），無網路權限，資料只存裝置本機。打包步驟見 `novelist-backup-query/references/apk-packaging.md`。

## 三、平台限制

功能都包在本 Skill 內，用到哪一層由使用者決定；做不到哪一層是 AI 平台的限制：

- 聊天版 AI（網頁／手機 app）只能產出 HTML 檔，無法打包 APK。
- AI Agent（能在本機執行程式的工具）可產出離線版並打包 APK。
- 離線 HTML 檔在 iOS 瀏覽器可開啟查詢；APK 為 Android 專屬，iOS 不適用。

### 官方文件說明（查證日期：2027-01-02）

以下依各平台官方文件整理安裝入口與付費條件，官方文件支援不等於已實測，未實測的平台不保證在你的帳號可用。先列 AI，再列 AI Agent，各組內依字母序；Copilot 不分個人／企業，付費條件註在欄內。要用的就是 `novelist-backup-query/` 資料夾，整個放進或上傳，不要只拿單一檔案（平台只收單檔時除外）。

AI：

| 平台 | 安裝（官方文件） | 官方連結 |
| --- | --- | --- |
| ChatGPT | Skills 只給 Business／Enterprise／Healthcare／Edu，個人方案未見官方支援；入口在側欄 Plugins → Skills 分頁，可建立或上傳 | [Skills in ChatGPT](https://help.openai.com/en/articles/20001066-skills-in-chatgpt) |
| Claude | Free／Pro／Max／Ultra／Team／Enterprise 可在 Customize > Skills 上傳自己的 Skill（需開啟 Code execution and file creation；Enterprise 需組織管理員啟用） | [Use skills in Claude](https://support.claude.com/en/articles/12512180-use-skills-in-claude) |
| Copilot | Skills 只給 Microsoft Copilot (Premium)，免費／Copilot Chat (Basic) 沒有 Skill 入口；Premium 才有上傳 SKILL.md／zip | [Create and edit skills with Copilot](https://support.microsoft.com/en-us/microsoft-365-copilot/create-edit-skills-copilot)、[Build Skills for Microsoft 365 Copilot Chat](https://learn.microsoft.com/en-us/plugins/build-copilot-chat-skills) |
| Gemini | Gemini web app Skills 頁上傳 SKILL.md／資料夾／zip（總計 100 MB／100 檔，SKILL.md 上限 10 MB）；手機 app 可用、不可上傳匯入 | [Create & manage skills for Gemini Apps](https://support.google.com/gemini/answer/17094296?hl=en&co=GENIE.Platform%3DAndroid) |
| Grok | 官方 Skills 文件目前是 Grok Build（原 Cursor）的 Agent Skills（見下方 Grok Build）；Grok 聊天本體未查到上傳 Skill 的官方入口 | [Skills · Grok Help](https://grok.com/help/customization/skills) |
| Muse | 把 repo 連結貼給 Muse，說「幫我安裝這個 Skill」，它放進自己工作區 `~/workspace/custom-skills/novelist-backup-query/`；手機、平板直接這樣講即可 | — |

AI Agent：

| 平台 | 安裝（官方文件） | 官方連結 |
| --- | --- | --- |
| Claude Code | 放 `~/.claude/skills/novelist-backup-query/` 或專案 `.claude/skills/novelist-backup-query/` | [Extend Claude with skills](https://code.claude.com/docs/en/skills) |
| Codex | 放專案 `.agents/skills/novelist-backup-query/` 或 `$HOME/.agents/skills/novelist-backup-query/` | [Skills – Plugins](https://developers.openai.com/plugins/concepts/skills) |
| Gemini CLI | 放專案 `.gemini/skills/novelist-backup-query/` 或 `.agents/skills/novelist-backup-query/`，個人用 `~/.gemini/skills/novelist-backup-query/` 或 `~/.agents/skills/novelist-backup-query/` | [Agent Skills \| Gemini CLI](https://geminicli.com/docs/cli/skills/) |
| GitHub Copilot | 放專案 `.github/skills/novelist-backup-query/`（或 `.claude/skills/`、`.agents/skills/`），個人用 `~/.copilot/skills/novelist-backup-query/` 或 `~/.agents/skills/novelist-backup-query/` | [Adding agent skills for GitHub Copilot CLI](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-skills) |
| Grok Build（原 Cursor，2026-11-30 改名；Windows／Mac／Linux 桌面版） | 放專案 `.cursor/skills/novelist-backup-query/` 或 `.agents/skills/novelist-backup-query/`，個人用 `~/.cursor/skills/novelist-backup-query/` 或 `~/.agents/skills/novelist-backup-query/`（.cursor 資料夾名不變） | [Agent skills](https://docs.grok.com/build/agents-window/skills) |
| OpenCode | 放專案 `.opencode/skills/novelist-backup-query/`，個人用 `~/.config/opencode/skills/novelist-backup-query/`（亦讀 `.claude/skills/`、`.agents/skills/`） | [Skills \| OpenCode](https://opencode.ai/docs/skills) |

本 Skill 需要執行 Python 3 腳本（標準函式庫即可）並讀取本機 `.nov` 備份檔：本機型 AI Agent（Claude Code、Codex、Gemini CLI、GitHub Copilot、Grok Build、OpenCode）官方文件都支援本機目錄與腳本執行；雲端型 AI（ChatGPT、Claude、Copilot、Gemini）多為沙箱執行、無網路，附件清單未列 `.nov`，改名 `.json`／`.txt` 上傳是未驗證的繞法，沙箱是否有 Python 3 也未逐一實測。

### 實測

目前實測只列 Muse，其他平台待測試，實測後再往下補，不列一排尚未實測。

- Muse：2027-01-01 套件測試：虛構範例《霧港圖書館》單元測試 12 項全過（匯入、去重四策略、增量匯入、關鍵字查詢、註解跨 AI 交換 byte-identical、衝突處理、HTML 檢視器），CLI smoke test 通過；這是套件測試，不等於其他 AI 實測。

## 快速開始

1. 安裝：把本 repo 連結貼給你的 AI，說「幫我安裝這個 Skill」（各平台入口見上方平台清單）。

```
https://github.com/xmasd26/lore-novelist-backup-query 幫我安裝這個 Skill
```

2. 匯入：把 Novelist 備份檔（.nov）交給 AI，說「匯入這個備份」，AI 建好卡片庫後即可查詢；分類方式照 `references/configuration.md` 在設定檔決定。
3. 使用：AI 輔助寫作時會先查設定再生成；也可輸入關鍵字讓 AI 搜尋。需要離線查詢時，叫 AI 產出離線版 HTML，或打包 Android APK。

需求：Python 3（標準函式庫即可，無需安裝套件）。

AI Agent 使用者可直接執行：

```bash
cd novelist-backup-query
# 用虛構範例驗證工具可用
python3 scripts/novelist_query.py import assets/example.nov \
  --config assets/example-config.json --out library.json
python3 scripts/novelist_query.py search library.json 銅鑰匙
python3 scripts/novelist_query.py viewer library.json --out viewer.html
```

換成自己的備份：把 `assets/example.nov` 換成你的 `.nov`，設定檔照 `references/configuration.md` 改成你的分類方式。更新備份時加 `--existing library.json` 做增量比對。

## 開發日誌

- 2027-01-01：v1.0.0 首個公開版。
- 2027-01-02：v2.0.0 加入離線版與 Android APK 打包。

## 關於 .nov 格式

Novelist 官方未公開備份檔格式規格。本工具的解析來自實際備份檔的結構觀察，可能隨 app 版本改變而失效；遇到解析失敗請附上（去除內容後的）結構資訊回報。本工具與 Novelist 及其開發者無關。

## 資料與隱私

- 工具不含任何資料庫與範例以外的內容；`assets/example.nov` 是完全虛構的範例專案。
- 你的備份只在本機處理。把備份交給雲端 AI 前，請自行評估該平台的資料政策。

## 測試

```bash
python3 -m unittest discover -s tests -v
```

涵蓋：匯入分類正確、排除標記與空殼跳過、關聯建立、搜尋計數與片段、上下篇、增量比對、重複四策略、標記匯出再匯入逐位元組一致、合併衝突規則、手動歸位、檢視器補充分層。

## 製作與聲明

- 由作者設計規格並指導，程式碼由 Muse 實作生成，作者驗收。
- 本工具為非官方工具，與 Novelist 及其開發者無關，未經 Novelist 背書或授權。

## 授權

PolyForm Noncommercial License 1.0.0：可免費使用、修改與分享，但**不得用於商業用途或販售營利**；散布時須保留版權與授權聲明。全文見 `LICENSE`。
