#Requires -Version 5.1
<#
.SYNOPSIS
  Launch the Star Trek Micro Player port in the Galaga cabinet view.
#>
[CmdletBinding()]
param(
    [switch]$Bare,
    [switch]$SetupOnly
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$MameDir = Join-Path $Root 'emulator\mame'
$MameExe = Join-Path $MameDir 'mame.exe'
$Setup = Join-Path $PSScriptRoot 'setup_emulator.ps1'
$Cabinet = Join-Path $PSScriptRoot 'cabinet_player.py'
$Cart = Join-Path $Root 'port\star_trek_mpp.68k.bin'
$Script = Join-Path $PSScriptRoot 'star_trek_input.lua'

if (-not (Test-Path $MameExe)) {
    Write-Host 'Emulator missing; running setup...'
    & $Setup
}

if (-not (Test-Path $MameExe)) {
    throw "MAME was not found at $MameExe"
}
if (-not (Test-Path $Cart)) {
    throw "Star Trek port image was not found at $Cart. Rebuild with: python port\build_port.py"
}
if (-not (Test-Path $Script)) {
    throw "Input script was not found at $Script"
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
    $cabinetArgs = @(
        $python.Prefix + @(
            $Cabinet,
            '--machine', 'genesis',
            '--cart', $Cart,
            '--script', $Script,
            '--title', 'Star Trek Micro Player',
            '--letterbox',
            '--keep-warning'
        )
    )
    Write-Host 'Starting Star Trek in the Galaga cabinet view'
    Write-Host 'Controls: arrows move, Left Ctrl fire/A, 1 = B, 2 = C, Left Alt credit/Start, Esc = quit'
    Write-Host 'The first screen is the pad diagnostic. Press Credit or Fire to continue.'
    & $python.File @cabinetArgs
    exit $LASTEXITCODE
}

$mameArgs = @(
    'genesis',
    '-cart', $Cart,
    '-window',
    '-skip_gameinfo',
    '-nomaximize',
    '-autoboot_script', $Script,
    '-autoboot_delay', '0'
)

Write-Host 'Starting MAME Genesis with the Star Trek port'
Write-Host 'Controls: arrows move, Left Ctrl fire/A, 1 = B, 2 = C, Left Alt credit/Start, Tab = menu, Esc = quit'
Push-Location $MameDir
try {
    & $MameExe @mameArgs
    exit $LASTEXITCODE
}
finally {
    Pop-Location
}
