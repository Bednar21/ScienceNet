@echo off
rem ScienceNet - TEST: lint, testy backendu, migracje, typy, build, E2E (kod 1 przy bledzie)
rem Dziala po dwukliku i z dowolnego katalogu (sciezka liczona od polozenia tego pliku).
setlocal
cd /d "%~dp0"
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\test.ps1" %*
set "SN_CODE=%ERRORLEVEL%"
if "%SCIENCENET_NOPAUSE%"=="1" exit /b %SN_CODE%
if not "%SN_CODE%"=="0" (
  echo.
  echo Kod wyjscia: %SN_CODE%. Nacisnij dowolny klawisz, aby zamknac okno.
  pause >nul
) else (
  echo.
  echo Nacisnij dowolny klawisz, aby zamknac okno.
  pause >nul
)
exit /b %SN_CODE%
