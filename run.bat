@echo off
setlocal

REM Đọc PORT/HOST từ .env nếu muốn, còn không dùng default trong code
python -m uvicorn app:app --host 0.0.0.0 --port 2001 --workers 1

pause
endlocal
