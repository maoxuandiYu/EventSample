@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "OPENBLAS_NUM_THREADS=1"
where uv >NUL 2>&1
if errorlevel 1 (
    echo Please install uv and Rust first. See README.md for setup.
    pause
    exit /b 1
)
curl.exe --silent --fail --max-time 2 http://127.0.0.1:8771/api/start -o NUL
if not errorlevel 1 (
    start "" "http://127.0.0.1:8771/"
    exit /b 0
)
uv run --locked python -m backend.server --open
if errorlevel 1 (
    pause
    exit /b 1
)
