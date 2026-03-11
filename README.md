# 🚀 IT 運維自動化監控系統 (Python + LINE Bot)

本系統提供視覺化介面，可針對伺服器（Ping）或網站（HTTP）進行定期健康檢查。
當目標中斷時即時推送 LINE 告警，並在恢復連線後發送通知。

##  使用展示
![LINE Bot 設定參考圖](assets/EX_GUI.jpg)

---

## 📁 目錄結構說明
* **ui_custom_tk.exe**：主程式介面，負責設定與啟動監控。
* **install_env.bat**：環境初始化工具，自動建立虛擬環境與安裝依賴。
* **scripts/**：存放核心邏輯 `monitor.py` 與 `requirements.txt`。
* **config.json / .env**：儲存監控目標與 LINE 密鑰之設定檔。

---

## 🛠️ 快速設置步驟

### 1. 環境初始化 (僅需執行一次)
雙擊執行 `[01_安裝環境_install_env.bat]`。系統將自動建立 `.venv` 虛擬環境並安裝所有必要套件，確保執行環境獨立且穩定。

### 2. 參數設定與執行
啟動 `[02_GUI_維運網路通知.exe]` 並完成以下設定：
* **LINE Bot 參數**：填入 Channel Access Token 與 User ID。
* **監控目標**：新增目標名稱、類型 (ping/http) 及網址/IP。
* **啟動監控**：點選 **[執行測試]**。系統將於背景啟動監控，執行訊息將即時回傳至 UI 視窗。

---

## 🔑 補充：LINE 帳號參數獲取指南
請登入 [LINE Official Account Manager](https://manager.line.biz/) 並進入您的機器人帳號後，依下列步驟操作：

| 參數名稱 | 獲取路徑步驟 | 說明 |
| :--- | :--- | :--- |
| **Channel Access Token** | 1. 點擊右上角「設定」<br>2. 點擊左側「Messaging API」<br>3. 點擊「LINE Developers Console」按鈕<br>4. 進入機器人設定頁面並滑至最下方 | 位於頁面底部，若為空請點擊「Issue」按鈕產生。 |
| **User ID** | 1. 點擊右上角「設定」<br>2. 點擊左側「Messaging API」<br>3. 點擊「LINE Developers Console」按鈕<br>4. 切換至「Basic settings」頁籤並滑至最下方 | 為 `U` 開頭的 33 字元字串。 |



![LINE Bot 設定參考圖](assets/QA_Line_Token&ID.jpg)

---

## 📝 警報邏輯說明
為避免訊息冗餘，系統僅在狀態「發生變動」時觸發通知：
* **首次偵測**：若目標狀態為 `DOWN`，立即發送告警。
* **故障觸發**：連線狀態由 `UP → DOWN` 時發送警報。
* **恢復觸發**：連線狀態由 `DOWN → UP` 時發送恢復通知。
* **靜默機制**：若狀態維持不變，僅記錄於 UI 日誌，不會重複發送 LINE 訊息。

---
## ☁️ 24H雲端部署
將 scripts\ `monitor.py`放置Github掛載雲端平台運行即可。