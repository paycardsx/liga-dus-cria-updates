@echo off
cd /d "%~dp0Launcher"
where pythonw >nul 2>nul
if errorlevel 1 (
    start "Liga Dus Cria" python launcher.py
) else (
    start "" pythonw launcher.py
)
exit
