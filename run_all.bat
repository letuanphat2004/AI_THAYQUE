@echo off
chcp 65001 >nul
call venv\Scripts\activate.bat

echo ============================================
echo   ShopAI — Chạy toàn bộ pipeline
echo ============================================

echo.
echo [BUOC 1] Sinh tập dữ liệu data_user500.csv...
python generate_data.py
if %errorlevel% neq 0 (echo [LOI] generate_data.py & pause & exit /b 1)

echo.
echo [BUOC 2] Huấn luyện RNN / LSTM / biLSTM...
python train_models.py
if %errorlevel% neq 0 (echo [LOI] train_models.py & pause & exit /b 1)

echo.
echo [BUOC 3] Xây dựng KB_Graph Neo4j (cần Neo4j đang chạy)...
python neo4j_graph.py
if %errorlevel% neq 0 (echo [CANH BAO] Neo4j không kết nối được - tiếp tục với pandas fallback)

echo.
echo [BUOC 4] Khởi động E-Commerce App...
echo Mở trình duyệt: http://localhost:5000
start "" "http://localhost:5000"
python app.py

pause
