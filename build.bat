@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul || (echo Python nao encontrado. Instale Python 3.12 e marque Add to PATH. & exit /b 1)
if not exist .venv (py -3.12 -m venv .venv || py -3 -m venv .venv)
call .venv\Scripts\activate.bat || exit /b 1
python -m pip install --upgrade pip || exit /b 1
python -m pip install -r requirements-dev.txt || exit /b 1
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
python -m pytest || exit /b 1
python -m PyInstaller --noconfirm pdf_splitter.spec || exit /b 1
echo.
echo Executavel gerado em: %CD%\dist\DivisorPDF\DivisorPDF.exe
endlocal
