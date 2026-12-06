@echo off
rem Relay for Windows 打包脚本（PyInstaller onefile, windowed）
chcp 65001 >nul
setlocal
where py >nul 2>nul
if %errorlevel%==0 (
  set PY=py
) else (
  set PY=python
)
%PY% -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name Relay ^
  --icon packaging\icon.ico ^
  --version-file packaging\version_info.txt ^
  main.py
if %errorlevel%==0 (
  echo.
  echo 打包完成: dist\Relay.exe
) else (
  echo 打包失败
)
endlocal
