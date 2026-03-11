import json
import os
import platform
import signal
import subprocess
import sys
import time
from datetime import datetime
from typing import Dict, List, Tuple

import requests
from dotenv import load_dotenv
from linebot.v3.messaging import (
    ApiClient,
    Configuration,
    MessagingApi,
    PushMessageRequest,
    TextMessage,
)

# 關閉 SSL 安全警告
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# 全域執行標誌，用於控制監控迴圈
running = True


# 處理系統終止訊號 (Ctrl+C) 的處理函式
def handle_exit(signum, frame):
    global running
    running = False
    print("\n【訊息】已收到停止訊號，正在關閉監控...")

# Ping 主機檢查函式，使用 ICMP 協議檢測主機可達性
def ping_host(host: str, timeout_sec: int) -> Tuple[bool, str]:
    # 根據作業系統選擇對應的 ping 命令參數
    is_windows = platform.system().lower().startswith("win")
    if is_windows:
        cmd = ["ping", "-n", "1", "-w", str(timeout_sec * 1000), host]
    else:
        cmd = ["ping", "-c", "1", "-W", str(timeout_sec), host]

    # 執行 ping 命令並解析結果
    result = subprocess.run(cmd, capture_output=True, text=True)
    success = result.returncode == 0
    detail = "連線成功" if success else (result.stdout + result.stderr).strip()
    return success, detail[:300]


# HTTP 檢查函式，透過 HTTP 請求檢測服務可用性
def check_http(url: str, timeout_sec: int) -> Tuple[bool, str]:
    try:
        # 發送 HTTP GET 請求 (忽略 SSL 憑證驗證)
        response = requests.get(url, verify=False)
        # 判斷狀態碼是否在 200-399 範圍內
        ok = 200 <= response.status_code < 400
        return ok, f"HTTP {response.status_code}"
    except requests.RequestException as exc:
        return False, str(exc)[:300]


# 透過 LINE Bot API 發送訊息的函式
def send_line_message(access_token: str, to_id: str, message: str) -> None:
    # 配置 LINE Bot API 客戶端
    config = Configuration(access_token=access_token)
    with ApiClient(config) as api_client:
        api = MessagingApi(api_client)
        # 推送文字訊息到指定用戶
        api.push_message(
            PushMessageRequest(
                to=to_id,
                messages=[TextMessage(text=message)],
            )
        )


# 從 JSON 檔案加載配置的函式
def load_config(config_path: str) -> Dict:
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f)


# 取得當前日期時間字串的函式
def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# 監控主迴圈，定期檢測所有目標的狀態
def monitor_loop(config: Dict, line_token: str, line_to: str) -> None:
    # 從配置取得監控間隔時間和目標清單
    interval = int(config.get("interval_seconds", 60))
    targets: List[Dict] = config.get("targets", [])
    # 紀錄上次檢測的狀態，用於偵測狀態變化
    last_status: Dict[str, bool] = {}

    # 驗證配置中是否有監控目標
    if not targets:
        print("【錯誤】在配置檔案中找不到任何監控目標。")
        return

    print(f"【訊息】監控已啟動。檢測間隔：{interval}秒，目標數：{len(targets)}")

    # 監控主迴圈，持續檢測所有目標
    while running:
        for target in targets:
            # 從配置中取得目標資訊
            name = target["name"]
            check_type = target["type"].lower()
            endpoint = target["target"]
            timeout_sec = int(target.get("timeout_seconds", 3))

            # 根據檢測類型執行對應的檢查
            if check_type == "ping":
                is_up, detail = ping_host(endpoint, timeout_sec)
            elif check_type == "http":
                is_up, detail = check_http(endpoint, timeout_sec)
            else:
                print(f"【警告】{name}：不支援的檢測類型 '{check_type}'，已跳過。")
                continue

            # 檢查狀態是否發生變化
            previous = last_status.get(name)
            last_status[name] = is_up
            status_text = "正常" if is_up else "異常"
            print(f"【{now_str()}】{name} ({endpoint}) => {status_text} ({detail})")

            # 狀態變化警報邏輯：檢測到從正常變為異常或首次異常時發送警報
            if previous is None and not is_up:
                message = (
                    f"🚨 【警報】{name} 已離線\n"
                    f"目標：{endpoint}\n"
                    f"時間：{now_str()}\n"
                    f"詳情：{detail}"
                )
                send_line_message(line_token, line_to, message)
                continue

            # 從正常變為異常時發送警報
            if previous is True and not is_up:
                message = (
                    f"🚨 【警報】{name} 已離線\n"
                    f"目標：{endpoint}\n"
                    f"時間：{now_str()}\n"
                    f"詳情：{detail}"
                )
                send_line_message(line_token, line_to, message)
            # 從異常恢復為正常時發送復原通知
            elif previous is False and is_up:
                message = (
                    f"✅ 【恢復】{name} 已恢復正常\n"
                    f"目標：{endpoint}\n"
                    f"時間：{now_str()}\n"
                    f"詳情：{detail}"
                )
                send_line_message(line_token, line_to, message)

        # 分段睡眠，以便快速回應使用者的終止命令 (Ctrl+C)
        sleep_left = interval
        while running and sleep_left > 0:
            time.sleep(min(1, sleep_left))
            sleep_left -= 1


# 程式主函式，初始化環境變數與配置
def main() -> None:
    # 加載環境變數
    load_dotenv()
    config_path = os.getenv("MONITOR_CONFIG", "config.json")
    line_token = os.getenv("LINE_CHANNEL_ACCESS_TOKEN", "").strip()
    line_to = os.getenv("LINE_TO", "").strip()

    # 驗證必要的環境變數是否已設定
    if not line_token or not line_to:
        print("【錯誤】缺少環境變數 LINE_CHANNEL_ACCESS_TOKEN 或 LINE_TO")
        sys.exit(1)

    # 驗證配置檔案是否存在
    if not os.path.exists(config_path):
        print(f"【錯誤】找不到配置檔案：{config_path}")
        sys.exit(1)

    # 註冊系統訊號處理器，以便優雅地關閉程式
    signal.signal(signal.SIGINT, handle_exit)
    signal.signal(signal.SIGTERM, handle_exit)

    # 啟動監控程式
    try:
        config = load_config(config_path)
        monitor_loop(config, line_token, line_to)
    except Exception as exc:
        print(f"【錯誤】發生未預期的錯誤：{exc}")
        sys.exit(1)


# 程式進入點
if __name__ == "__main__":
    main()
