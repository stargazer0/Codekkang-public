@echo off
chcp 65001 > nul
cd /d "%~dp0"
echo ==========================================================
echo   코드깡 서버를 시작합니다
echo   이 컴퓨터:  http://127.0.0.1:8000
echo   휴대폰(같은 와이파이에 연결한 뒤 아래 주소로 접속):
for /f "usebackq delims=" %%i in (`powershell -NoProfile -Command "Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.InterfaceAlias -notmatch 'VMware|VirtualBox|Loopback|vEthernet' -and $_.IPAddress -notlike '169.254.*' -and $_.IPAddress -ne '127.0.0.1' } | ForEach-Object { $_.IPAddress }"`) do echo               http://%%i:8000
echo   휴대폰에서 안 열리면 Windows 방화벽에서 Python 허용을 눌러주세요.
echo   종료하려면 이 창에서 Ctrl+C 를 누르세요
echo ==========================================================
python -c "import fastapi, uvicorn" 2> nul || python -m pip install -r requirements.txt
start "" http://127.0.0.1:8000/
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
pause
