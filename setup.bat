@echo off
chcp 65001 >nul
echo ============================================
echo   SETUP - ShopAI E-Commerce System
echo ============================================

:: Kiểm tra Python
python --version 2>nul
if %errorlevel% neq 0 (
    echo [LỖI] Python chưa được cài đặt!
    echo Tải Python tại: https://www.python.org/downloads/
    echo Nhớ tích "Add Python to PATH" khi cài đặt.
    pause
    exit /b 1
)

:: Tạo môi trường ảo
echo [1] Tạo virtual environment...
python -m venv venv
call venv\Scripts\activate.bat

:: Cài gói
echo [2] Cài đặt packages...
pip install --upgrade pip -q
pip install tensorflow pandas numpy scikit-learn matplotlib seaborn flask flask-cors neo4j anthropic python-dotenv -q

:: Sao chép .env
if not exist .env (
    copy .env.example .env
    echo [3] Đã tạo .env - hãy điền API keys nếu cần
)

echo.
echo [OK] Setup hoàn tất!
echo Chạy: run_all.bat
pause
