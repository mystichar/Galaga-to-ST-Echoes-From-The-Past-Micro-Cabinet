#Requires -Version 5.1
<#
.SYNOPSIS
  Launch the Galaga Micro Player / Pocket Player / Pixel Pocket firmware in MAME.
#>
[CmdletBinding()]
param(
    [ValidateSet('mygalag', 'mygalaga', 'mygalagb')]
    [string]$Machine = 'mygalag',
    [switch]$NoRotate,
    [switch]$Bare,
    [switch]$SetupOnly
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$MameDir = Join-Path $Root 'emulator\mame'
$MameExe = Join-Path $MameDir 'mame.exe'
$RomsDir = Join-Path $MameDir 'roms'
$Setup = Join-Path $PSScriptRoot 'setup_emulator.ps1'
$Cabinet = Join-Path $PSScriptRoot 'cabinet_player.py'

$romZip = Join-Path $RomsDir "$Machine.zip"
if (-not (Test-Path $MameExe) -or -not (Test-Path $romZip)) {
    Write-Host 'Emulator or ROM set missing; running setup...'
    & $Setup
}

if (-not (Test-Path $MameExe)) {
    throw "MAME was not found at $MameExe"
}
if (-not (Test-Path $romZip)) {
    throw "ROM set was not found at $romZip"
}

if ($SetupOnly) {
    Write-Host 'Setup complete.'
    return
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

if (-not $Bare) {
    $python = Get-PythonLaunch
    if (-not $python) {
        throw 'Python 3 was not found. Install Python or relaunch with -Bare for a plain MAME window.'
    }
    $cabinetArgs = @($python.Prefix + @($Cabinet, '--machine', $Machine))
    if ($NoRotate) {
        $cabinetArgs += '--norotate'
    }
    Write-Host "Starting cabinet view for $Machine"
    Write-Host 'Controls: arrows move, Left Ctrl fire, Left Alt credit, 1 = 1 Player, 2 = 2 Players, Home/H = HOME, Tab = menu, Esc = quit'
    & $python.File @cabinetArgs
    exit $LASTEXITCODE
}

$mameArgs = @(
    $Machine,
    '-rompath', $RomsDir,
    '-window',
    '-skip_gameinfo',
    '-nomaximize'
)
if ($NoRotate) {
    $mameArgs += '-norotate'
}

Write-Host "Starting MAME $Machine"
Write-Host 'If MAME shows a red warning, press any key to continue.'
Write-Host 'Controls: arrows move, Left Ctrl fire, Left Alt credit, 1 = 1 Player, 2 = 2 Players, Tab = menu, Esc = quit'
Push-Location $MameDir
try {
    & $MameExe @mameArgs
    exit $LASTEXITCODE
}
finally {
    Pop-Location
}
