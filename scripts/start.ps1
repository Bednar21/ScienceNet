# START: przygotowanie, migracje, uruchomienie API i portalu, kontrola gotowości, otwarcie przeglądarki.
#   -Demo       nowa, odrębna baza demonstracyjna w data\demo-RRRRMMDD-GGMMSS (dane użytkownika nietknięte)
#   -ContinueDemo  ponowny start z NAJNOWSZĄ bazą demonstracyjną (np. pokaz restartu w trakcie prezentacji)
#   -NoBrowser  bez otwierania przeglądarki
param([switch]$Demo, [switch]$ContinueDemo, [switch]$NoBrowser)
if ($ContinueDemo) { $Demo = [switch]$true }

. (Join-Path $PSScriptRoot 'setup.ps1')

$started = @()
try {
    Write-Host ''
    Write-Host 'ScienceNet — uruchamianie' -ForegroundColor White
    Write-Host "Katalog projektu: $Root"

    # 1. Czy już działa? Ponowne wywołanie nie tworzy drugiej kopii procesów.
    $state = Read-State
    if ($state) {
        $alive = (Test-OwnProcess $state.backend) -and (Test-OwnProcess $state.frontend)
        if ($alive) {
            if ($Demo -and -not $state.demo) {
                throw 'ScienceNet już działa ze zwykłą bazą. Zatrzymaj go (STOP.cmd), a potem uruchom tryb demo.'
            }
            Write-Ok "ScienceNet już działa: portal $($state.web_url), API $($state.api_url)"
            if (-not $NoBrowser) { Start-Process $state.web_url }
            exit 0
        }
        Write-Warn2 'Znaleziono nieaktualny zapis procesów — porządkuję (bez zatrzymywania obcych procesów).'
        Stop-ProjectProcesses -Quiet
    }

    # 2. Narzędzia i zależności projektu (instalowane tylko przy zmianach).
    Write-Step 'Sprawdzanie środowiska'
    Initialize-Backend
    $node = Initialize-Frontend
    Initialize-Build $node '.next'

    # 3. Konfiguracja i porty.
    $cfg = Read-DotEnv
    $apiPref = if ($cfg['SCIENCENET_API_PORT']) { [int]$cfg['SCIENCENET_API_PORT'] } else { 8000 }
    $webPref = if ($cfg['SCIENCENET_WEB_PORT']) { [int]$cfg['SCIENCENET_WEB_PORT'] } else { 3000 }
    $apiPort = Get-FreePort $apiPref
    $webPort = Get-FreePort $webPref
    if ($webPort -eq $apiPort) { $webPort = Get-FreePort ($apiPort + 1) }
    if ($apiPort -ne $apiPref) { Write-Warn2 "Port $apiPref jest zajęty — API użyje portu $apiPort" }
    if ($webPort -ne $webPref) { Write-Warn2 "Port $webPref jest zajęty — portal użyje portu $webPort" }
    $apiUrl = "http://127.0.0.1:$apiPort"
    $webUrl = "http://127.0.0.1:$webPort"

    if ($ContinueDemo) {
        $last = Get-ChildItem (Join-Path $Root 'data') -Directory -Filter 'demo-*' -ErrorAction SilentlyContinue |
            Sort-Object Name | Select-Object -Last 1
        if (-not $last) { throw 'Brak bazy demonstracyjnej do wznowienia. Najpierw uruchom DEMO.cmd (albo START.cmd -Demo).' }
        $dataDir = $last.FullName
        Write-Ok "Tryb demonstracyjny: wznowienie bazy $dataDir"
    } elseif ($Demo) {
        $dataDir = Join-Path $Root ('data\demo-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
        Write-Ok "Tryb demonstracyjny: nowa baza w $dataDir"
    } elseif ($cfg['SCIENCENET_DATA_DIR']) {
        $dataDir = $cfg['SCIENCENET_DATA_DIR']
        if (-not [IO.Path]::IsPathRooted($dataDir)) { $dataDir = Join-Path $Root $dataDir }
    } else {
        $dataDir = Join-Path $Root 'data'
    }
    New-Item -ItemType Directory -Force $dataDir, $LogDir, $RunDir | Out-Null
    $env:SCIENCENET_DATA_DIR = $dataDir
    $env:SCIENCENET_API_PORT = "$apiPort"
    $env:SCIENCENET_FRONTEND_ORIGINS = "http://127.0.0.1:$webPort,http://localhost:$webPort"
    $env:SCIENCENET_API_BASE = $apiUrl

    # 4. Migracje bazy (działają także na pustej bazie).
    Write-Step 'Migracje bazy danych (alembic upgrade head)'
    Invoke-Checked 'Migracje' $VenvPython @('-m', 'alembic', 'upgrade', 'head') $Backend
    Write-Ok "Baza: $(Join-Path $dataDir 'sciencenet.db')"

    # 5. Uruchomienie usług wyłącznie na 127.0.0.1.
    # Start przez ShellExecute (Start-Process bez przekierowań) => usługi NIE dziedziczą uchwytów
    # tego okna/potoku. Wyjście kierujemy do plików w logs\ poleceniem cmd /c ... >> plik.
    function Start-HiddenService([string]$Exe, [string]$Arguments, [string]$WorkDir, [string]$Out, [string]$Err) {
        $line = '/d /s /c ""' + $Exe + '" ' + $Arguments + ' 1>>"' + $Out + '" 2>>"' + $Err + '""'
        return Start-Process -FilePath $env:ComSpec -ArgumentList $line -WorkingDirectory $WorkDir -WindowStyle Hidden -PassThru
    }
    Write-Step 'Uruchamianie API (FastAPI + Uvicorn)'
    $backendLog = Join-Path $LogDir 'backend-console.log'
    $backendErr = Join-Path $LogDir 'backend-error.log'
    $b = Start-HiddenService $VenvPython "-m uvicorn app.main:create_app --factory --host 127.0.0.1 --port $apiPort" $Backend $backendLog $backendErr
    $started += $b
    Write-Step 'Uruchamianie portalu (Next.js)'
    $frontendLog = Join-Path $LogDir 'frontend-console.log'
    $frontendErr = Join-Path $LogDir 'frontend-error.log'
    $f = Start-HiddenService $node.Exe "node_modules/next/dist/bin/next start -H 127.0.0.1 -p $webPort" $Frontend $frontendLog $frontendErr
    $started += $f

    # 6. Kontrola gotowości.
    try {
        $h = Wait-Http "$apiUrl/health" 60 $b 'API'
        $health = $h.Content | ConvertFrom-Json
        if ($health.status -ne 'ok') { throw "API zgłasza stan: $($h.Content)" }
        Write-Ok "API gotowe: $apiUrl (schemat bazy $($health.schema_revision))"
    } catch { Show-LogTail $backendErr; Show-LogTail $backendLog; throw }
    try {
        [void](Wait-Http "$webUrl/" 90 $f 'Portal')
        Write-Ok "Portal gotowy: $webUrl"
    } catch { Show-LogTail $frontendErr; Show-LogTail $frontendLog; throw }

    # 7. Zapis stanu (do weryfikacji w STOP.cmd i przy kolejnym START.cmd).
    function New-Entry($proc, [int]$port, [string]$marker) {
        $info = Get-ProcessInfo $proc.Id
        return [ordered]@{ pid = $proc.Id; port = $port; marker = $marker;
            started = $info.CreationDate.ToUniversalTime().ToString('o') }
    }
    $stateObj = [ordered]@{
        backend = New-Entry $b $apiPort 'app.main:create_app'
        frontend = New-Entry $f $webPort 'next/dist/bin/next'
        api_url = $apiUrl; web_url = $webUrl; data_dir = $dataDir; demo = [bool]$Demo
        started_at = (Get-Date).ToString('o')
    }
    $stateObj | ConvertTo-Json | Set-Content -Path $StateFile -Encoding UTF8

    Write-Host ''
    Write-Host 'ScienceNet działa.' -ForegroundColor Green
    Write-Host "  Portal:      $webUrl"
    Write-Host "  API:         $apiUrl"
    Write-Host "  Swagger UI:  $apiUrl/docs"
    Write-Host "  Baza:        $(Join-Path $dataDir 'sciencenet.db')"
    Write-Host "  Logi:        $(Join-Path $LogDir 'backend.log')  (podgląd na żywo: LOGI.cmd)"
    Write-Host '  Zatrzymanie: STOP.cmd'
    if (-not $NoBrowser) { Start-Process $webUrl }
    exit 0
} catch {
    Write-Fail $_.Exception.Message
    foreach ($p in $started) {
        if ($p -and -not $p.HasExited) { & taskkill.exe /PID $p.Id /T /F | Out-Null }
    }
    Write-Host 'Uruchomienie nie powiodło się. Szczegóły powyżej oraz w katalogu logs\.' -ForegroundColor Red
    exit 1
}
