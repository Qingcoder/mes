@echo off
chcp 65001 >nul
cd /d "%~dp0backend"
title Daimon MES - Backend HTTPS (Camera)

set "VPY=%~dp0backend\.venv\Scripts\python.exe"
if not exist "%VPY%" (
  echo [ERROR] 虚拟环境不存在，请先运行 启动后端.bat
  pause
  exit /b 1
)
if not exist "%~dp0backend\certs\mes.crt" (
  echo [ERROR] HTTPS 证书不存在，请先生成证书
  pause
  exit /b 1
)

set "LANIP="
for /f "delims=" %%i in ('powershell -NoProfile -Command "(Get-NetIPAddress -AddressFamily IPv4 | Where-Object {$_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*'} | Select-Object -First 1).IPAddress"') do set "LANIP=%%i"

echo ==========================================
echo   Daimon MES Backend HTTPS :8443
echo ==========================================
echo.
echo   手机相机必须走 HTTPS，请打开：
if defined LANIP (echo   https://%LANIP%:8443/m/login) else (echo   https://电脑局域网IP:8443/m/login)
echo.
echo   首次访问会提示证书不受信任，选择“继续/信任”即可。
echo.

"%VPY%" -m uvicorn app.main:app --host 0.0.0.0 --port 8443 --ssl-keyfile certs\mes.key --ssl-certfile certs\mes.crt
pause
