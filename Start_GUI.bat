@echo off
where pythonw >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    start "" pythonw "%~dp0launch_gui.pyw"
) else (
    python "%~dp0main.py" --gui
)
