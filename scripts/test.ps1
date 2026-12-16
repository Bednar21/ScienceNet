# TEST: komplet kontroli jakości. Zwraca kod 1, jeśli którakolwiek kontrola się nie powiedzie.
#   -Live     dodatkowo test na żywo z prawdziwym API NASA (osobna baza tymczasowa)
#   -SkipE2E  bez testów Playwright
# Testy NIE dotykają bazy użytkownika ani działającej aplikacji: używają katalogów tymczasowych,
# osobnych portów (8100/3100) i osobnej kompilacji frontendu (.next-test).
param([switch]$Live, [switch]$SkipE2E)

. (Join-Path $PSScriptRoot 'setup.ps1')

$results = [System.Collections.Generic.List[object]]::new()
function Invoke-Check([string]$Name, [scriptblock]$Body) {
    Write-Step $Name
    $sw = [Diagnostics.Stopwatch]::StartNew()
    try {
        & $Body
        $results.Add([pscustomobject]@{ Kontrola = $Name; Wynik = 'OK'; Czas = '{0:n1} s' -f $sw.Elapsed.TotalSeconds })
        Write-Ok $Name
    } catch {
        $results.Add([pscustomobject]@{ Kontrola = $Name; Wynik = 'BŁĄD'; Czas = '{0:n1} s' -f $sw.Elapsed.TotalSeconds })
        Write-Fail "$Name — $($_.Exception.Message)"
    }
}

$node = $null
$tmp = Join-Path ([IO.Path]::GetTempPath()) ('sciencenet-test ' + [guid]::NewGuid().ToString('N').Substring(0, 8))
try {
    Write-Step 'Przygotowanie zależności (także narzędzi testowych)'
    Initialize-Backend -Dev
    $node = Initialize-Frontend

    Invoke-Check 'Lint Pythona (ruff)' {
        Invoke-Checked 'ruff' $VenvPython @('-m', 'ruff', 'check', 'app', 'tests', 'alembic') $Backend
    }
    Invoke-Check 'Materiały narzędziowe (drawio, BPMN, CSV, SVG)' {
        Invoke-Checked 'sprawdz_materialy' $VenvPython @('-X', 'utf8', (Join-Path $PSScriptRoot 'materialy\sprawdz_materialy.py'))
    }
    Invoke-Check 'Testy backendu (pytest)' {
        Invoke-Checked 'pytest' $VenvPython @('-m', 'pytest', '-q') $Backend
    }
    Invoke-Check 'Migracje od zera (upgrade / downgrade / upgrade / check)' {
        New-Item -ItemType Directory -Force $tmp | Out-Null
        $old = $env:SCIENCENET_DATA_DIR
        $env:SCIENCENET_DATA_DIR = Join-Path $tmp 'migracje ś'
        try {
            foreach ($step in @(@('upgrade', 'head'), @('downgrade', 'base'), @('upgrade', 'head'), @('check'))) {
                Invoke-Checked "alembic $($step -join ' ')" $VenvPython (@('-m', 'alembic') + $step) $Backend
            }
        } finally { $env:SCIENCENET_DATA_DIR = $old }
    }
    Invoke-Check 'Lint frontendu (ESLint)' {
        Invoke-Checked 'eslint' $node.Exe @('node_modules/eslint/bin/eslint.js', '.', '--max-warnings=0') $Frontend
    }
    Invoke-Check 'Kontrola typów (tsc --noEmit)' {
        Invoke-Checked 'tsc' $node.Exe @('node_modules/typescript/bin/tsc', '--noEmit') $Frontend
    }
    Invoke-Check 'Produkcyjny build Next.js (.next-test)' {
        $env:SCIENCENET_DIST_DIR = '.next-test'
        try { Invoke-Checked 'next build' $node.Exe @('node_modules/next/dist/bin/next', 'build') $Frontend }
        finally { Remove-Item Env:SCIENCENET_DIST_DIR -ErrorAction SilentlyContinue }
    }
    if (-not $SkipE2E) {
        Invoke-Check 'Testy E2E (Playwright, Chromium)' {
            $browsers = Join-Path $env:LOCALAPPDATA 'ms-playwright'
            if (-not (Get-ChildItem $browsers -Filter 'chromium-*' -ErrorAction SilentlyContinue)) {
                Write-Step 'Instalacja przeglądarki Chromium dla Playwright'
                Invoke-Checked 'playwright install' $node.Exe @('node_modules/@playwright/test/cli.js', 'install', 'chromium') $Frontend
            }
            # Porty testowe 8100/3100; gdy zajęte — kolejne wolne (konfiguracja Playwright czyta E2E_*_PORT).
            $env:E2E_API_PORT = "$(Get-FreePort 8100)"
            $env:E2E_WEB_PORT = "$(Get-FreePort 3100)"
            if ($env:E2E_WEB_PORT -eq $env:E2E_API_PORT) { $env:E2E_WEB_PORT = "$(Get-FreePort ([int]$env:E2E_API_PORT + 1))" }
            Write-Ok "Porty E2E: API $($env:E2E_API_PORT), portal $($env:E2E_WEB_PORT)"
            $env:SCIENCENET_DIST_DIR = '.next-test'
            try { Invoke-Checked 'playwright' $node.Exe @('node_modules/@playwright/test/cli.js', 'test') $Frontend }
            finally { Remove-Item Env:SCIENCENET_DIST_DIR, Env:E2E_API_PORT, Env:E2E_WEB_PORT -ErrorAction SilentlyContinue }
        }
    }
    if ($Live) {
        Invoke-Check 'Test na żywo z prawdziwym API NASA' {
            Invoke-Checked 'pytest -m live' $VenvPython @('-m', 'pytest', '-m', 'live', '-q') $Backend
        }
    }
} catch {
    $results.Add([pscustomobject]@{ Kontrola = 'Przygotowanie'; Wynik = 'BŁĄD'; Czas = '' })
    Write-Fail $_.Exception.Message
} finally {
    Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
}

Write-Host ''
Write-Host 'Podsumowanie testów' -ForegroundColor White
$results | Format-Table -AutoSize | Out-String | Write-Host
$failed = @($results | Where-Object { $_.Wynik -ne 'OK' }).Count
if ($failed -gt 0) {
    Write-Host "Nieudane kontrole: $failed" -ForegroundColor Red
    exit 1
}
Write-Host 'Wszystkie kontrole zakończone powodzeniem.' -ForegroundColor Green
exit 0
