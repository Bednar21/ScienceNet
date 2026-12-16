# STOP: zatrzymuje wyłącznie zweryfikowane procesy tego projektu (PID + czas startu + linia poleceń).
. (Join-Path $PSScriptRoot 'common.ps1')
try {
    Write-Step 'Zatrzymywanie ScienceNet'
    $state = Read-State
    Stop-ProjectProcesses
    if ($state) {
        foreach ($port in @($state.backend.port, $state.frontend.port)) {
            $deadline = (Get-Date).AddSeconds(10)
            while (-not (Test-PortFree ([int]$port)) -and (Get-Date) -lt $deadline) { Start-Sleep -Milliseconds 300 }
            if (Test-PortFree ([int]$port)) { Write-Ok "Port $port wolny" } else { Write-Warn2 "Port $port nadal zajęty (inny proces?)" }
        }
    }
    exit 0
} catch {
    Write-Fail $_.Exception.Message
    exit 1
}
