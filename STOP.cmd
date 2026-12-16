@echo off
rem ScienceNet - STOP: zatrzymanie wylacznie procesow tego projektu
rem Dziala po dwukliku i z dowolnego katalogu (sciezka liczona od polozenia tego pliku).
setlocal
cd /d "%~dp0"
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\stop.ps1" %*
set "SN_CODE=%ERRORLEVEL%"
if "%SCIENCENET_NOPAUSE%"=="1" exit /b %SN_CODE%
if not "%SN_CODE%"=="0" (
  echo.
  echo Kod wyjscia: %SN_CODE%. Nacisnij dowolny klawisz, aby zamknac okno.
  pause >nul
) else (
  timeout /t 4 >nul 2>&1
)
exit /b %SN_CODE%
