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
    [switch]$SetupOnly
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$MameDir = Join-Path $Root 'emulator\mame'
$MameExe = Join-Path $MameDir 'mame.exe'
$RomsDir = Join-Path $MameDir 'roms'
$Setup = Join-Path $PSScriptRoot 'setup_emulator.ps1'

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
