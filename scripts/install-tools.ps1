# Instalacja brakujących, bezpłatnych narzędzi systemowych przez WinGet (dla bieżącego użytkownika,
# gdy pakiet to wspiera). Uruchamiaj tylko na nowym komputerze; istniejące wersje są pozostawiane.
. (Join-Path $PSScriptRoot 'common.ps1')
$winget = Get-Command winget -ErrorAction SilentlyContinue
if (-not $winget) { Write-Fail 'Brak WinGet (App Installer). Zainstaluj go ze Sklepu Microsoft lub pobierz narzędzia ręcznie.'; exit 1 }
$plan = @()
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { $plan += @{ Id = 'Git.Git'; Scope = 'user' } }
if (-not (Find-Python)) { $plan += @{ Id = 'Python.Python.3.15'; Scope = 'user' } }
if (-not (Find-Node)) { $plan += @{ Id = 'OpenJS.NodeJS.LTS'; Scope = '' } }
if (-not (Get-Command code -ErrorAction SilentlyContinue)) { $plan += @{ Id = 'Microsoft.VisualStudioCode'; Scope = 'user' } }
if ($plan.Count -eq 0) { Write-Ok 'Wszystkie narzędzia są już zainstalowane.'; exit 0 }
foreach ($p in $plan) {
    Write-Step "winget install $($p.Id)"
    $wargs = @('install', '--id', $p.Id, '-e', '--accept-package-agreements', '--accept-source-agreements')
    if ($p.Scope) { $wargs += @('--scope', $p.Scope) }
    & winget @wargs
    if ($LASTEXITCODE -ne 0) { Write-Warn2 "Instalacja $($p.Id) zwróciła kod $LASTEXITCODE" }
}
Write-Host 'Zamknij i otwórz ponownie okno terminala (odświeżenie PATH), potem uruchom START.cmd.' -ForegroundColor Cyan
