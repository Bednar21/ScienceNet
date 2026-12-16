# LOGI: podgląd logów backendu na żywo — widać osobno [DB] odczyt z SQLite, [NASA] wyjście do NASA
# i [OBRAZ] pobieranie plików graficznych. Ctrl+C kończy podgląd (aplikacja działa dalej).
. (Join-Path $PSScriptRoot 'common.ps1')
$log = Join-Path $LogDir 'backend.log'
if (-not (Test-Path $log)) {
    New-Item -ItemType Directory -Force $LogDir | Out-Null
    New-Item -ItemType File $log | Out-Null
}
Write-Host "Podgląd: $log  (Ctrl+C — koniec)" -ForegroundColor Cyan
Get-Content $log -Tail 20 -Wait -Encoding UTF8 | ForEach-Object {
    $color = if ($_ -match '\[NASA\]') { 'Yellow' } elseif ($_ -match '\[DB\]') { 'Green' } elseif ($_ -match '\[OBRAZ\]') { 'Cyan' } elseif ($_ -match 'WARNING|ERROR') { 'Red' } else { 'Gray' }
    Write-Host $_ -ForegroundColor $color
}
