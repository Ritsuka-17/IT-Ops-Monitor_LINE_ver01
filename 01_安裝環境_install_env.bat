@echo off
setlocal
chcp 65001 > nul

echo [1/3] 正在檢查虛擬環境...
if not exist ".venv" (
    echo 正在建立新的虛擬環境...
    python -m venv .venv
) else (
    echo 虛擬環境已存在，跳過建立。
)

echo [2/3] 正在啟動環境並安裝套件...
call .venv\Scripts\activate

REM --- 修改重點：指定 scripts 資料夾內的路徑 ---
python -m pip install --upgrade pip
pip install -r scripts\requirements.txt

echo [3/3] 環境準備就緒！
echo.
echo 現在可以關閉此視窗，並執行 ui_custom_tk.exe。
pause