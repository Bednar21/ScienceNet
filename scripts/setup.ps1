# Przygotowanie zależności projektu (wywoływane przez start.ps1 i test.ps1).
# Instaluje tylko to, co się zmieniło: porównuje skróty plików blokad z zapisanymi znacznikami.

. (Join-Path $PSScriptRoot 'common.ps1')

function Initialize-Backend([switch]$Dev) {
    if (-not (Test-Path $VenvPython)) {
        $py = Find-Python
        if (-not $py) {
            throw "Nie znaleziono Pythona >= 3.12. Zainstaluj go poleceniem:`n    winget install --id Python.Python.3.15 --scope user`n(albo uruchom scripts\install-tools.ps1), a potem ponownie START.cmd."
        }
        Write-Step "Tworzenie środowiska .venv (Python $($py.Version))"
        $venvArgs = @($py.Args) + @('-m', 'venv', (Join-Path $Root '.venv'))
        Invoke-Checked 'Tworzenie .venv' $py.Exe $venvArgs
    }
    $files = @(@{ Name = 'runtime'; File = (Join-Path $Backend 'requirements.txt') })
    if ($Dev) { $files += @{ Name = 'dev'; File = (Join-Path $Backend 'requirements-dev.txt') } }
    foreach ($f in $files) {
        $stamp = Join-Path $Root ".venv\.sciencenet-$($f.Name)"
        $hash = Get-TextHash @($f.File, (Join-Path $Backend 'requirements.txt'))
        $current = if (Test-Path $stamp) { (Get-Content $stamp -Raw).Trim() } else { '' }
        if ($current -ne $hash) {
            Write-Step "Instalacja zależności Pythona ($($f.Name))"
            Invoke-Checked 'pip install' $VenvPython @('-m', 'pip', 'install', '--disable-pip-version-check', '-q', '-r', $f.File)
            Set-Content -Path $stamp -Value $hash -Encoding ASCII
        }
    }
    Write-Ok 'Zależności backendu gotowe'
}

function Initialize-Frontend {
    $node = Find-Node
    if (-not $node) {
        throw "Nie znaleziono Node.js >= 20.9 (zalecane LTS). Zainstaluj poleceniem:`n    winget install --id OpenJS.NodeJS.LTS`n(albo uruchom scripts\install-tools.ps1), a potem ponownie START.cmd."
    }
    $env:Path = (Split-Path $node.Exe) + ';' + $env:Path
    $lock = Join-Path $Frontend 'package-lock.json'
    $stamp = Join-Path $Frontend 'node_modules\.sciencenet-lock'
    $hash = Get-TextHash @($lock)
    $current = if (Test-Path $stamp) { (Get-Content $stamp -Raw).Trim() } else { '' }
    if ($current -ne $hash) {
        Write-Step "Instalacja zależności npm (npm ci, Node $($node.Version))"
        Invoke-Checked 'npm ci' $node.Npm @('ci', '--no-audit', '--no-fund') $Frontend
        Set-Content -Path $stamp -Value $hash -Encoding ASCII
    }
    Write-Ok 'Zależności frontendu gotowe'
    return $node
}

function Get-FrontendSourceHash {
    $paths = 'app', 'components', 'lib', 'public', 'next.config.ts', 'tsconfig.json', 'package-lock.json' |
        ForEach-Object { Join-Path $Frontend $_ }
    return Get-TextHash $paths
}

function Initialize-Build($Node, [string]$DistDir = '.next') {
    $out = Join-Path $Frontend $DistDir
    $stamp = Join-Path $out '.sciencenet-src'
    $hash = Get-FrontendSourceHash
    $current = if (Test-Path $stamp) { (Get-Content $stamp -Raw).Trim() } else { '' }
    if (-not (Test-Path (Join-Path $out 'BUILD_ID')) -or $current -ne $hash) {
        Write-Step "Budowanie frontendu (next build -> $DistDir)"
        $env:SCIENCENET_DIST_DIR = $DistDir
        try {
            Invoke-Checked 'next build' $Node.Exe @('node_modules/next/dist/bin/next', 'build') $Frontend
        } finally { Remove-Item Env:SCIENCENET_DIST_DIR -ErrorAction SilentlyContinue }
        Set-Content -Path $stamp -Value $hash -Encoding ASCII
    }
    Write-Ok "Kompilacja frontendu aktualna ($DistDir)"
}
