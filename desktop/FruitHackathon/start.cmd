@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv .venv || goto failed
)
".venv\Scripts\python.exe" prepare_weights.py || goto failed
if not exist ".venv\fruit-deps-v1.ok" (
    ".venv\Scripts\python.exe" -m pip install torch==2.9.1 torchvision==0.24.1 --index-url https://download.pytorch.org/whl/cpu || goto failed
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto failed
    type nul > ".venv\fruit-deps-v1.ok"
)
".venv\Scripts\python.exe" run_app.py || goto failed
exit /b 0
:failed
echo Could not start FruitHackathon. Check that Python 3.12 is installed and read README.md.
pause
exit /b 1
