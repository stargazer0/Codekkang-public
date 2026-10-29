@echo off
chcp 65001 > nul
cd /d "%~dp0"
echo ==========================================
echo   CcleCcle 서버를 시작합니다
echo   접속 주소: http://127.0.0.1:8000
echo   종료하려면 이 창에서 Ctrl+C 를 누르세요
echo ==========================================
python -c "import fastapi, uvicorn" 2> nul || python -m pip install -r requirements.txt
start "" http://127.0.0.1:8000/
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
pause
