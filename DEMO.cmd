@echo off
rem ScienceNet - DEMO: start z NOWA, odrebna baza demonstracyjna (data\demo-RRRRMMDD-GGMMSS).
rem Baza uzytkownika data\sciencenet.db pozostaje nietknieta. Restart tej samej bazy demo: START.cmd -ContinueDemo
rem Dziala po dwukliku i z dowolnego katalogu (sciezka liczona od polozenia tego pliku).
setlocal
cd /d "%~dp0"
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start.ps1" -Demo %*
set "SN_CODE=%ERRORLEVEL%"
if "%SCIENCENET_NOPAUSE%"=="1" exit /b %SN_CODE%
if not "%SN_CODE%"=="0" (
  echo.
  echo Kod wyjscia: %SN_CODE%. Nacisnij dowolny klawisz, aby zamknac okno.
  pause >nul
) else (
  timeout /t 8 >nul 2>&1
)
exit /b %SN_CODE%
