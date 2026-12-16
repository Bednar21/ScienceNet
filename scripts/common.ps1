# Wspólne funkcje skryptów ScienceNet (Windows PowerShell 5.1+).
# Plik zapisany w UTF-8 z BOM, aby PowerShell 5.1 poprawnie czytał polskie znaki.

$ErrorActionPreference = 'Stop'
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }

$Script:Root = Split-Path -Parent $PSScriptRoot
$Script:Backend = Join-Path $Root 'backend'
$Script:Frontend = Join-Path $Root 'frontend'
$Script:RunDir = Join-Path $Root 'run'
$Script:LogDir = Join-Path $Root 'logs'
$Script:StateFile = Join-Path $RunDir 'state.json'
$Script:VenvPython = Join-Path $Root '.venv\Scripts\python.exe'
$env:NEXT_TELEMETRY_DISABLED = '1'   # bez wysyłania telemetrii Next.js
$env:PYTHONUTF8 = '1'

function Write-Step([string]$Text) { Write-Host "==> $Text" -ForegroundColor Cyan }
function Write-Ok([string]$Text) { Write-Host "    OK  $Text" -ForegroundColor Green }
function Write-Warn2([string]$Text) { Write-Host "    UWAGA  $Text" -ForegroundColor Yellow }
function Write-Fail([string]$Text) { Write-Host "    BŁĄD  $Text" -ForegroundColor Red }

function Invoke-Checked {
    # Uruchamia program, pokazuje jego wyjście i przerywa przy niezerowym kodzie wyjścia.
    param([string]$What, [string]$File, [string[]]$Arguments, [string]$WorkDir = $Root)
    Push-Location $WorkDir
    try {
        & $File @Arguments
        $code = $LASTEXITCODE
    } finally { Pop-Location }
    if ($code -ne 0) { throw "$What zakończone kodem $code" }
}

function Get-TextHash([string[]]$Paths) {
    # Skrót zawartości plików/katalogów — do wykrywania, czy trzeba ponownie instalować/budować.
    $sha = [System.Security.Cryptography.SHA256]::Create()
    $sb = New-Object System.Text.StringBuilder
    foreach ($p in $Paths) {
        if (-not (Test-Path $p)) { continue }
        $items = if ((Get-Item $p).PSIsContainer) {
            Get-ChildItem $p -Recurse -File | Sort-Object FullName
        } else { @(Get-Item $p) }
        foreach ($f in $items) {
            $h = [BitConverter]::ToString($sha.ComputeHash([IO.File]::ReadAllBytes($f.FullName)))
            [void]$sb.Append($f.FullName.Substring($Root.Length)).Append('=').Append($h).Append("`n")
        }
    }
    return [BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($sb.ToString()))).Replace('-', '')
}

function Read-DotEnv {
    # Czyta .env (KLUCZ=wartość); brakujący plik tworzy z .env.example, nie nadpisując istniejącego.
    $envFile = Join-Path $Root '.env'
    $example = Join-Path $Root '.env.example'
    if (-not (Test-Path $envFile) -and (Test-Path $example)) {
        Copy-Item $example $envFile
        Write-Ok 'Utworzono .env na podstawie .env.example'
    }
    $map = @{}
    if (Test-Path $envFile) {
        foreach ($line in [IO.File]::ReadAllLines($envFile, [Text.Encoding]::UTF8)) {
            $t = $line.Trim()
            if ($t -eq '' -or $t.StartsWith('#') -or -not $t.Contains('=')) { continue }
            $k, $v = $t.Split('=', 2)
            $map[$k.Trim()] = $v.Trim().Trim('"')
        }
    }
    return $map
}

function Find-Python {
    # Zwraca polecenie Pythona >= 3.12 (z pominięciem aliasu ze Sklepu Microsoft).
    $candidates = @()
    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) { $candidates += , @($py.Source, '-3') }
    $python = Get-Command python -ErrorAction SilentlyContinue
    if ($python -and $python.Source -notlike '*WindowsApps*') { $candidates += , @($python.Source) }
    foreach ($c in $candidates) {
        try {
            $exe = $c[0]; $extra = @($c | Select-Object -Skip 1)
            $out = & $exe @extra -c "import sys; print('%d.%d' % sys.version_info[:2]); print(int(sys.version_info >= (3, 12)))" 2>$null
            if ($LASTEXITCODE -eq 0 -and $out -and $out[-1] -eq '1') {
                return @{ Exe = $exe; Args = $extra; Version = $out[0] }
            }
        } catch { }
    }
    return $null
}

function Find-Node {
    $node = Get-Command node -ErrorAction SilentlyContinue
    $candidates = @()
    if ($node) { $candidates += $node.Source }
    $candidates += (Join-Path $env:ProgramFiles 'nodejs\node.exe')
    $candidates += (Join-Path $env:LOCALAPPDATA 'Programs\nodejs\node.exe')
    foreach ($exe in $candidates) {
        if ($exe -and (Test-Path $exe)) {
            $v = (& $exe --version 2>$null)
            if ($v -match '^v(\d+)\.(\d+)') {
                $major = [int]$Matches[1]; $minor = [int]$Matches[2]
                if ($major -gt 20 -or ($major -eq 20 -and $minor -ge 9)) {
                    $npm = Join-Path (Split-Path $exe) 'npm.cmd'
                    return @{ Exe = $exe; Npm = $npm; Version = $v }
                }
            }
        }
    }
    return $null
}

function Test-PortFree([int]$Port) {
    $listener = $null
    try {
        $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Parse('127.0.0.1'), $Port)
        $listener.Start()
        return $true
    } catch { return $false } finally { if ($listener) { $listener.Stop() } }
}

function Get-FreePort([int]$Preferred) {
    for ($p = $Preferred; $p -lt $Preferred + 50; $p++) {
        if (Test-PortFree $p) { return $p }
    }
    throw "Brak wolnego portu w zakresie $Preferred-$($Preferred + 49)"
}

function Get-ProcessInfo([int]$ProcessId) {
    return Get-CimInstance Win32_Process -Filter "ProcessId=$ProcessId" -ErrorAction SilentlyContinue
}

function Test-OwnProcess($Entry) {
    # Proces jest „nasz”, jeśli żyje, ma ten sam czas startu co zapisany i jego linia
    # poleceń zawiera znacznik usługi ScienceNet. Chroni to przed zabiciem obcego procesu,
    # który dostał ten sam numer PID po restarcie systemu.
    if (-not $Entry -or -not $Entry.pid) { return $false }
    $p = Get-ProcessInfo ([int]$Entry.pid)
    if (-not $p) { return $false }
    $started = $p.CreationDate.ToUniversalTime().ToString('o')
    if ($started -ne $Entry.started) { return $false }
    return ($p.CommandLine -like "*$($Entry.marker)*")
}

function Read-State {
    if (-not (Test-Path $StateFile)) { return $null }
    try { return Get-Content $StateFile -Raw -Encoding UTF8 | ConvertFrom-Json } catch { return $null }
}

function Stop-ProjectProcesses([switch]$Quiet) {
    $state = Read-State
    if (-not $state) {
        if (-not $Quiet) { Write-Ok 'Brak zapisanych procesów ScienceNet (nic do zatrzymania).' }
        return
    }
    foreach ($name in 'frontend', 'backend') {
        $entry = $state.$name
        if (-not $entry) { continue }
        if (Test-OwnProcess $entry) {
            & taskkill.exe /PID $entry.pid /T /F | Out-Null
            Write-Ok "Zatrzymano $name (PID $($entry.pid), port $($entry.port))"
        } elseif (-not $Quiet) {
            Write-Ok "$name (PID $($entry.pid)) już nie działa lub nie jest procesem ScienceNet — pomijam"
        }
    }
    Remove-Item $StateFile -Force -ErrorAction SilentlyContinue
}

function Wait-Http([string]$Url, [int]$TimeoutSec, $Process, [string]$Name) {
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        if ($Process -and $Process.HasExited) { throw "$Name zakończył działanie (kod $($Process.ExitCode)) przed gotowością" }
        try {
            $r = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3
            if ($r.StatusCode -eq 200) { return $r }
        } catch { }
        Start-Sleep -Milliseconds 500
    }
    throw "$Name nie odpowiedział pod $Url w ciągu $TimeoutSec s"
}

function Show-LogTail([string]$Path, [int]$Lines = 25) {
    if (Test-Path $Path) {
        Write-Host "---- ostatnie wiersze: $Path ----" -ForegroundColor DarkGray
        Get-Content $Path -Tail $Lines -Encoding UTF8 | ForEach-Object { Write-Host "    $_" }
    }
}
