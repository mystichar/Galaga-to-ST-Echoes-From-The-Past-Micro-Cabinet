#Requires -Version 5.1
<#
.SYNOPSIS
  Launch the Star Trek Micro Player port on the Galaga cabinet machine.
#>
[CmdletBinding()]
param(
    [switch]$Bare,
    [switch]$Rotate,
    [switch]$SetupOnly
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$MameDir = Join-Path $Root 'emulator\mame'
$MameExe = Join-Path $MameDir 'mame.exe'
$Setup = Join-Path $PSScriptRoot 'setup_emulator.ps1'
$Cabinet = Join-Path $PSScriptRoot 'cabinet_player.py'
$Flash = Join-Path $Root 'port\star_trek_mpp.bin'
$RomsDir = Join-Path $MameDir 'roms-star-trek'
$CfgDir = Join-Path $MameDir 'cfg-star-trek'
$RomZip = Join-Path $RomsDir 'mygalag.zip'
$InnerName = 'galaga_standup_s29al016d70tfi02_00012249.bin'

if (-not (Test-Path $MameExe)) {
    Write-Host 'Emulator missing; running setup...'
    & $Setup
}

if (-not (Test-Path $MameExe)) {
    throw "MAME was not found at $MameExe"
}
if (-not (Test-Path $Flash)) {
    throw "Star Trek flash image was not found at $Flash. Rebuild with: python port\build_port.py"
}

function Get-PythonLaunch {
    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) {
        return @{ File = $py.Source; Prefix = @('-3') }
    }
    $python = Get-Command python -ErrorAction SilentlyContinue
    if ($python) {
        return @{ File = $python.Source; Prefix = @() }
    }
    return $null
}

$python = Get-PythonLaunch
if (-not $python) {
    throw 'Python 3 was not found. It is required to package the Star Trek flash image.'
}

New-Item -ItemType Directory -Force -Path $RomsDir, $CfgDir | Out-Null
$packager = @'
import pathlib, sys, zipfile
flash = pathlib.Path(sys.argv[1])
zip_path = pathlib.Path(sys.argv[2])
inner = sys.argv[3]
data = flash.read_bytes()
if len(data) != 2097152:
    raise SystemExit(f"{flash} is not a 2 MB flash image")
zip_path.parent.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
    zf.writestr(inner, data)
print(f"packaged {zip_path} ({len(data)} bytes)")
'@
$packagerPath = Join-Path $env:TEMP 'pack_star_trek_mygalag.py'
Set-Content -Path $packagerPath -Value $packager -Encoding UTF8
& $python.File @($python.Prefix + @($packagerPath, $Flash, $RomZip, $InnerName))
if ($LASTEXITCODE -ne 0) {
    throw "Star Trek ROM packaging failed with exit code $LASTEXITCODE"
}

if ($SetupOnly) {
    Write-Host 'Setup complete.'
    return
}

if (-not $Bare) {
    $cabinetArgs = @(
        $python.Prefix + @(
            $Cabinet,
            '--machine', 'mygalag',
            '--rompath', $RomsDir,
            '--cfg-directory', $CfgDir,
            '--title', 'Star Trek Micro Player',
            '--skin', 'echoes'
        )
    )
    if (-not $Rotate) {
        $cabinetArgs += @('--norotate', '--letterbox')
    }
    Write-Host 'Starting Star Trek on the Galaga Micro Player machine'
    Write-Host 'This uses the same Firecore MAME build as Galaga, plus the flash image that will be burned.'
    Write-Host 'Controls: arrows move, Left Ctrl fire/A, 1 = B, 2 = C, Left Alt credit/Start, Esc = quit'
    Write-Host 'The first screen is the pad diagnostic. Press Fire, 1, 2, or Credit to continue.'
    & $python.File @cabinetArgs
    exit $LASTEXITCODE
}

$mameArgs = @(
    'mygalag',
    '-rompath', $RomsDir,
    '-cfg_directory', $CfgDir,
    '-window',
    '-skip_gameinfo',
    '-nomaximize'
)
if (-not $Rotate) {
    $mameArgs += '-norotate'
}

Write-Host 'Starting Firecore MAME mygalag with the Star Trek flash image'
Write-Host 'Controls: arrows move, Left Ctrl fire/A, 1 = B, 2 = C, Left Alt credit/Start, Tab = menu, Esc = quit'
Push-Location $MameDir
try {
    & $MameExe @mameArgs
    exit $LASTEXITCODE
}
finally {
    Pop-Location
}
