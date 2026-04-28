@echo off
rem Double-click this file (or pin a shortcut to it in shell:startup) to
rem launch ZhType silently in the system tray. Uses pythonw.exe so there's
rem no console window. Logs go nowhere by default — to debug, run
rem `python -m zhtype.main --no-tray` from a regular shell instead.

setlocal
set "ZHTYPE_PYTHONW=C:\Users\yehao\anaconda3\envs\zhtype\pythonw.exe"

if not exist "%ZHTYPE_PYTHONW%" (
    echo [ZhType] pythonw.exe not found at %ZHTYPE_PYTHONW%.
    echo [ZhType] Edit start_zhtype.bat to point at your conda env's pythonw.exe.
    pause
    exit /b 1
)

start "" "%ZHTYPE_PYTHONW%" -m zhtype.main
endlocal
