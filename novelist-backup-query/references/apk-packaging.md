# 轉 APK 規格（Android，iOS 不做）

把離線版單檔 HTML 包成 Android APK，讓使用者像 App 一樣開啟查詢。iOS 不做：iOS 無法用同樣方式側載安裝，需要 App Store 流程，不在本 Skill 範圍。

## 前提與分層

一套 Skill 包全部，使用者用到哪一層自己決定：AI 輔助寫作查詢、產出離線 HTML、轉 APK。平台做不到哪一層是平台限制：聊天版 AI 通常只能交付 HTML 檔；能執行本機指令與檔案操作的 AI Agent 才能照本規格產出 APK。做不到時明說是平台限制，不要假裝完成。

## 步驟

1. 先產出離線版 HTML（分類名稱在 AI 這層先定好）：`python3 scripts/novelist_query.py offline <backup.nov> --config <config.json> [--annotations annotations.json] --out index.html`。離線版內建匯入新備份功能，使用者日後可自行在 App 內匯入新 .nov 更新資料，不必回 AI 重產；標記／補充包也可匯入匯出。
2. 準備工具鏈：JDK 17 與 Android SDK（platform android-34、build-tools 34.0.0）。沒有就先安裝，或明說缺工具鏈無法打包。
3. 用範本打包：`HTML=index.html OUT=<名稱>.apk ANDROID_SDK=<sdk 路徑> JAVA_HOME=<jdk17 路徑> bash assets/android/build-apk.sh`。範本是手寫 WebView 外殼（assets/android/），無第三方相依；APK 無 INTERNET 權限、完全離線，資料只存裝置本機，排除 Android Auto Backup。
4. 簽署：未指定 KEYSTORE 時腳本產生測試金鑰（個人試裝用）；正式發佈要用自己的 release keystore，放在 repo 之外、不可提交進版本控制。金鑰遺失後新版無法覆蓋更新舊版，必須先提醒使用者保管。
5. 驗證後才交付：`apksigner verify` 通過、`aapt dump permissions` 無權限（尤其無 INTERNET）、APK 內含 assets/index.html。回報檔案大小與 SHA-256。安裝時 Android 會跳未知來源警告，屬側載正常現象，事先說明。

## 界限

- App 名稱預設「小說查詢」，package 預設 app.novelistquery；使用者要改名在打包前改 strings.xml 與 APP_ID，改 package 後視為不同 App、不能覆蓋舊版。
- 離線版與 APK 內含使用者未公開寫作內容，交付與保管比照備份檔本身，不公開、不上傳。
- 本規格產出的是個人側載 APK，不含上架 Google Play 的流程與審核要求。
