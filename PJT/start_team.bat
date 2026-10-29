@echo off
chcp 65001 > nul
cd /d "%~dp0"
echo ==========================================
echo   CcleCcle 서버를 시작합니다
echo   접속 주소: http://127.0.0.1:8000
echo   종료하려면 이 창에서 Ctrl+C 를 누르세요
echo ==========================================
python -c "import fastapi, uvicorn" 2> nul || python -m pip install -r requirements.txt
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /c:"IPv4"') do for /f "tokens=*" %%b in ("%%a") do echo   팀원 접속 주소: http://%%b:8000
start "" http://127.0.0.1:8000/
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
pause
