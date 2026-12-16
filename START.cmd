@echo off
rem ScienceNet - START: przygotowanie, migracje, uruchomienie API i portalu, otwarcie przegladarki
rem Dziala po dwukliku i z dowolnego katalogu (sciezka liczona od polozenia tego pliku).
setlocal
cd /d "%~dp0"
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start.ps1" %*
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
