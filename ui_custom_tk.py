import customtkinter as ctk
import json
import os
import subprocess
import sys
import threading
import queue
from tkinter import messagebox
from dotenv import load_dotenv, dotenv_values

# ===== 顏色與字體規範 =====
COLOR_PRIMARY = "#1F6AA5"    # 主色調：深藍
COLOR_SUCCESS = "#28A745"    # 成功：綠
COLOR_DANGER = "#CB3C33"     # 危險/停止：紅
COLOR_BG_SUB = "#FFFFFF"     # 內層區塊底色

# 字體設定 (最小14，主題16~18粗體，不使用標楷體)
FONT_MAIN = ("Microsoft JhengHei", 14)
FONT_BOLD = ("Microsoft JhengHei", 14, "bold")
FONT_HEADER = ("Microsoft JhengHei", 16, "bold")
FONT_TITLE = ("Microsoft JhengHei", 18, "bold")

# 設定 CustomTkinter 外觀
ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")

# 預設檔案路徑
CONFIG_PATH = "config.json"
ENV_PATH = ".env"

# 全域變數
current_process = None
reading_thread = None
update_thread = None
stop_reading = False
output_queue = queue.Queue()

# ===== 邏輯處理函式 =====

def load_config():
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except: pass
    return {"interval_seconds": 60, "targets": []}

def load_env():
    if os.path.exists(ENV_PATH):
        env_dict = dotenv_values(ENV_PATH)
        entry_token.delete(0, ctk.END)
        entry_token.insert(0, env_dict.get("LINE_CHANNEL_ACCESS_TOKEN", ""))
        entry_to.delete(0, ctk.END)
        entry_to.insert(0, env_dict.get("LINE_TO", ""))

def save_env():
    token = entry_token.get().strip()
    to_user = entry_to.get().strip()
    env_content = f"LINE_CHANNEL_ACCESS_TOKEN={token}\nLINE_TO={to_user}\nMONITOR_CONFIG=config.json\n"
    try:
        with open(ENV_PATH, "w", encoding="utf-8") as f:
            f.write(env_content)
        load_dotenv(ENV_PATH, override=True)
    except Exception as e:
        messagebox.showerror("錯誤", f"保存 .env 失敗: {e}")

def save_to_json():
    try:
        interval = int(entry_interval.get())
        targets = []
        for i in range(len(target_entries)):
            entries = target_entries[i]
            targets.append({
                "name": entries["name"].get().strip(),
                "type": entries["type"].get().strip(),
                "target": entries["target"].get().strip(),
                "timeout_seconds": int(entries["timeout"].get())
            })

        data = {"interval_seconds": interval, "targets": targets}
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        save_env()
        message_text.insert("end", "✅ 設定已儲存到 config.json 和 .env！\n")
        return True
    except ValueError:
        message_text.insert("end", "❌ 錯誤：間隔時間和超時秒數必須是數字\n")
        return False
    except Exception as e:
        message_text.insert("end", f"❌ 錯誤：儲存失敗: {str(e)}\n")
        return False

# ===== 執行緒監控函式 =====

def read_output():
    while not stop_reading and current_process.poll() is None:
        output = current_process.stdout.readline()
        if output:
            output_queue.put(output)
    output_queue.put(None)

def update_ui():
    while True:
        output = output_queue.get()
        if output is None:
            app.after(0, lambda: message_text.insert("end", "\n【系統】監控已結束。\n"))
            app.after(0, lambda: run_test_btn.configure(text="▶️ 執行監控", fg_color=COLOR_SUCCESS, command=run_test))
            break
        app.after(0, lambda o=output: message_text.insert("end", o))
        app.after(0, lambda: message_text.see("end"))

def run_test():
    global current_process, reading_thread, update_thread, stop_reading
    if not save_to_json(): return
    
    message_text.delete("1.0", "end")
    message_text.insert("1.0", "【系統】正在偵測環境並啟動腳本...\n")
    
    # 1. 取得 EXE 所在的根目錄
    base_path = os.path.dirname(__file__) if '__file__' in locals() else os.getcwd()
    
    # 2. 修改 monitor.py 的路徑 (指向 scripts 資料夾)
    # 注意：這裡我們將路徑組合為 base_path/scripts/monitor.py
    monitor_script_path = os.path.join(base_path, "scripts", "monitor.py")
    
    # 3. 虛擬環境路徑 (假設 .venv 依然留在根目錄)
    venv_python = os.path.join(base_path, ".venv", "Scripts", "python.exe")
    
    if os.path.exists(venv_python):
        python_exe = venv_python
    else:
        python_exe = sys.executable 

    # 檢查腳本檔案是否存在，避免 Popen 報錯
    if not os.path.exists(monitor_script_path):
        messagebox.showerror("錯誤", f"找不到監控腳本：\n{monitor_script_path}")
        return

    try:
        current_process = subprocess.Popen(
            [python_exe, monitor_script_path], # 使用新的腳本路徑
            cwd=base_path, # 工作目錄維持在根目錄，這樣 monitor.py 才能讀到根目錄的 .env
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            env=dict(os.environ, PYTHONUNBUFFERED='1'),
            creationflags=subprocess.CREATE_NO_WINDOW
        )
        
        stop_reading = False
        reading_thread = threading.Thread(target=read_output, daemon=True)
        update_thread = threading.Thread(target=update_ui, daemon=True)
        reading_thread.start()
        update_thread.start()
        
        run_test_btn.configure(text="⏹️ 停止監控", fg_color="#DC3545", command=stop_test)
        
    except Exception as e:
        messagebox.showerror("啟動失敗", f"無法啟動：\n{str(e)}")

def stop_test():
    global current_process, stop_reading
    if current_process:
        stop_reading = True
        current_process.terminate()
        run_test_btn.configure(text="▶️ 執行監控", fg_color=COLOR_SUCCESS, command=run_test)

# ===== UI 組件構建 =====

def add_target():
    idx = len(target_frames)
    frame = ctk.CTkFrame(scrollable_frame, corner_radius=10, fg_color=COLOR_BG_SUB)
    frame.pack(padx=15, pady=8, fill="x")
    target_frames.append(frame)

    # 第一行：標題與刪除
    header = ctk.CTkFrame(frame, fg_color="transparent")
    header.pack(fill="x", padx=10, pady=5)
    ctk.CTkLabel(header, text=f"🎯 目標 {idx+1}", font=FONT_BOLD).pack(side="left")
    ctk.CTkButton(header, text="✕ 刪除", width=60, height=24, fg_color="transparent", 
                  text_color=COLOR_DANGER, font=FONT_MAIN, hover_color="#E0E0E0", 
                  command=lambda: delete_target(frame)).pack(side="right")

    # 第二行：名稱輸入
    name_e = ctk.CTkEntry(frame, placeholder_text="目標名稱 (例如: 辦公室網路)", height=35, font=FONT_MAIN)
    name_e.pack(padx=15, pady=5, fill="x")

    # 第三行：類型與網址
    row2 = ctk.CTkFrame(frame, fg_color="transparent")
    row2.pack(padx=15, pady=5, fill="x")
    type_e = ctk.CTkEntry(row2, placeholder_text="ping/http", width=100, height=35, font=FONT_MAIN)
    type_e.pack(side="left", padx=(0, 10))
    url_e = ctk.CTkEntry(row2, placeholder_text="IP 或 URL (例如 8.8.8.8)", height=35, font=FONT_MAIN)
    url_e.pack(side="left", fill="x", expand=True)

    # 第四行：超時秒數
    row3 = ctk.CTkFrame(frame, fg_color="transparent")
    row3.pack(padx=15, pady=(5, 10), fill="x")
    ctk.CTkLabel(row3, text="超時秒數:", font=FONT_MAIN).pack(side="left", padx=(0, 5))
    time_e = ctk.CTkEntry(row3, width=60, height=30, font=FONT_MAIN)
    time_e.pack(side="left")
    time_e.insert(0, "3")

    target_entries.append({"name": name_e, "type": type_e, "target": url_e, "timeout": time_e, "frame": frame})

def delete_target(frame):
    for i, entries in enumerate(target_entries):
        if entries["frame"] == frame:
            frame.destroy()
            target_entries.pop(i)
            target_frames.pop(i)
            break

# ===== 主程式佈局 =====

app = ctk.CTk()
app.title("IT 運維監控設定工具")
app.geometry("700x1080") # 調整視窗高度以容納標題

# --- 標題區域 ---
title_box = ctk.CTkFrame(app, corner_radius=15, fg_color=COLOR_PRIMARY)
title_box.pack(padx=20, pady=20, fill="x")
ctk.CTkLabel(title_box, text="🚀 IT 運維監控設定工具", font=FONT_TITLE, text_color="white").pack(pady=15)

# --- 基本設定區域 ---
basic_box = ctk.CTkFrame(app, corner_radius=15)
basic_box.pack(padx=20, pady=(0, 20), fill="x")

ctk.CTkLabel(basic_box, text="⚙️ 基本設定", font=FONT_HEADER).pack(anchor="w", pady=(15, 5), padx=20)

content_box = ctk.CTkFrame(basic_box, fg_color="transparent")
content_box.pack(fill="x", padx=15, pady=(0, 15))

# 左側: 監控間隔 (優化寬度與間距)
left_box = ctk.CTkFrame(content_box, fg_color=COLOR_BG_SUB, corner_radius=10)
left_box.pack(side="left", padx=(5, 10), fill="y")
ctk.CTkLabel(left_box, text="⏱️ 監控間隔", font=FONT_BOLD).pack(anchor="w", pady=(10, 5), padx=20)
ctk.CTkLabel(left_box, text="間隔秒數：", font=FONT_MAIN).pack(anchor="w", padx=20)
entry_interval = ctk.CTkEntry(left_box, width=100, height=35, justify="center", font=FONT_MAIN)
entry_interval.pack(padx=25, pady=(5, 15))

# 右側: LINE Bot 設定
right_box = ctk.CTkFrame(content_box, fg_color=COLOR_BG_SUB, corner_radius=10)
right_box.pack(side="left", fill="both", expand=True, padx=(0, 5))
ctk.CTkLabel(right_box, text="🔑 LINE Bot 設定", font=FONT_BOLD).pack(anchor="w", pady=(10, 5), padx=15)
ctk.CTkLabel(right_box, text="Channel Access Token：", font=FONT_MAIN).pack(anchor="w", padx=15)
entry_token = ctk.CTkEntry(right_box, placeholder_text="請貼上 Token", height=30, font=FONT_MAIN)
entry_token.pack(padx=15, pady=(0, 8), fill="x")
ctk.CTkLabel(right_box, text="User ID：", font=FONT_MAIN).pack(anchor="w", padx=15)
entry_to = ctk.CTkEntry(right_box, placeholder_text="Uxxxxxxxxxxxxxx", height=30, font=FONT_MAIN)
entry_to.pack(padx=15, pady=(0, 15), fill="x")

# --- 監控目標區域 ---
target_title_frame = ctk.CTkFrame(app, fg_color="transparent")
target_title_frame.pack(padx=20, pady=(0, 5), fill="x")
ctk.CTkLabel(target_title_frame, text="🎯 監控目標", font=FONT_HEADER).pack(anchor="w")

scrollable_frame = ctk.CTkScrollableFrame(app, fg_color="transparent")
scrollable_frame.pack(padx=20, pady=(0, 15), fill="both", expand=True)

# --- 執行訊息區域 ---
msg_title_frame = ctk.CTkFrame(app, fg_color="transparent")
msg_title_frame.pack(padx=20, pady=(0, 5), fill="x")
ctk.CTkLabel(msg_title_frame, text="📋 執行訊息", font=FONT_HEADER).pack(anchor="w")

message_text = ctk.CTkTextbox(app, height=160, font=FONT_MAIN) # 終端機訊息用等寬字體更專業
message_text.pack(padx=20, pady=(0, 15), fill="x")
message_text.insert("1.0", "執行後監測的內容將顯示在此處...\n")

# --- 底部按鈕區域 ---
btn_box = ctk.CTkFrame(app, fg_color="transparent")
btn_box.pack(fill="x", padx=20, pady=(0, 20))

add_btn = ctk.CTkButton(btn_box, text="➕ 新增目標", fg_color="#6C757D", font=FONT_BOLD, height=40, command=add_target)
add_btn.pack(side="left", padx=5, expand=True)

save_btn = ctk.CTkButton(btn_box, text="💾 儲存設定", fg_color=COLOR_PRIMARY, font=FONT_BOLD, height=40, command=save_to_json)
save_btn.pack(side="left", padx=5, expand=True)

run_test_btn = ctk.CTkButton(btn_box, text="▶️ 執行測試", fg_color=COLOR_SUCCESS, font=FONT_BOLD, height=40, command=run_test)
run_test_btn.pack(side="left", padx=5, expand=True)

# ===== 初始化載入 =====
target_frames, target_entries = [], []
conf = load_config()
entry_interval.insert(0, str(conf.get("interval_seconds", 60)))
load_env()

for t in conf.get("targets", []):
    add_target()
    target_entries[-1]["name"].insert(0, t.get("name", ""))
    target_entries[-1]["type"].insert(0, t.get("type", ""))
    target_entries[-1]["target"].insert(0, t.get("target", ""))
    target_entries[-1]["timeout"].delete(0, ctk.END)
    target_entries[-1]["timeout"].insert(0, str(t.get("timeout_seconds", 3)))

if not target_entries: add_target()

app.mainloop()