@echo off
setlocal
python main.py
if errorlevel 1 (
  echo.
  echo Magic Resume could not start. Check that Python and PySide6 are installed.
  pause
)
