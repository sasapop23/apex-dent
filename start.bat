@echo off
cd /d "%~dp0"

if not exist "certs\cert.pem" (
  python generate_cert.py
  if errorlevel 1 (
    echo Не удалось создать сертификат.
    pause
    exit /b 1
  )
)

netstat -ano | findstr ":8443" | findstr "LISTENING" >nul
if errorlevel 1 (
  start "Apex HTTPS" cmd /k python server.py
  timeout /t 2 /nobreak >nul
)

start "" "http://127.0.0.1:8080"
