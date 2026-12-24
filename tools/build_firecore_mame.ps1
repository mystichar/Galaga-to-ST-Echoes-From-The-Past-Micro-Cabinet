#Requires -Version 5.1
<#
.SYNOPSIS
  Build the Firecore MAME revision used by this project and install it for play.
#>
[CmdletBinding()]
param(
    [string]$SourceDir = 'C:\mame-firecore',
    [string]$MsysRoot = 'C:\msys64',
    [int]$Jobs = 0,
    [switch]$SkipBuild
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$PatchRoot = Join-Path $Root 'patches\mame'
$SumsPath = Join-Path $PatchRoot 'SHA256SUMS'
$MameDir = Join-Path $Root 'emulator\mame'
$PlayExe = Join-Path $MameDir 'mame.exe'
$OfficialExe = Join-Path $MameDir 'mame0289.exe'
$Commit = 'fddb14821437e7db28144f90a59c0e7f3fd6acfa'
$RepoUrl = 'https://github.com/mamedev/mame.git'
$OfficialMameSize = 316431360

function Get-Sha256([string]$Path) {
    return (Get-FileHash -Algorithm SHA256 -Path $Path).Hash.ToLowerInvariant()
}

function Convert-ToMsysPath([string]$WindowsPath) {
    $full = [System.IO.Path]::GetFullPath($WindowsPath)
    if ($full -notmatch '^[A-Za-z]:\\') {
        throw "MSYS2 builds need a drive-letter path, got $full"
    }
    $drive = $full.Substring(0, 1).ToLowerInvariant()
    $rest = $full.Substring(2).Replace('\', '/')
    return "/$drive$rest"
}

if ($Jobs -le 0) {
    $Jobs = [Math]::Max(1, [Environment]::ProcessorCount)
}

$Bash = Join-Path $MsysRoot 'usr\bin\bash.exe'
$Gxx = Join-Path $MsysRoot 'ucrt64\bin\g++.exe'
$Make = Join-Path $MsysRoot 'ucrt64\bin\mingw32-make.exe'
if (-not (Test-Path $Make)) {
    $Make = Join-Path $MsysRoot 'ucrt64\bin\make.exe'
}
$UcrtPython = Join-Path $MsysRoot 'ucrt64\bin\python.exe'
$Git = Get-Command git -ErrorAction SilentlyContinue

if (-not (Test-Path $Bash) -or -not (Test-Path $Gxx) -or -not (Test-Path $Make) -or -not (Test-Path $UcrtPython)) {
    throw @"
MSYS2 UCRT64 build tools were not found under $MsysRoot.
Install MSYS2, then from the UCRT64 shell run:
  pacman -S --needed git make mingw-w64-ucrt-x86_64-gcc mingw-w64-ucrt-x86_64-python
"@
}
if (-not $Git) {
    throw 'Git was not found on PATH. It is required to fetch the pinned MAME source.'
}
if (-not (Test-Path $SumsPath)) {
    throw "Missing $SumsPath"
}

$expected = @{}
Get-Content $SumsPath | ForEach-Object {
    if ($_ -match '^([0-9a-f]{64})  (.+)$') {
        $expected[$Matches[2]] = $Matches[1]
    }
}
if ($expected.Count -eq 0) {
    throw "No file hashes found in $SumsPath"
}

New-Item -ItemType Directory -Force -Path $SourceDir | Out-Null
$gitDir = Join-Path $SourceDir '.git'
if (-not (Test-Path $gitDir)) {
    Write-Host "Fetching MAME $Commit into $SourceDir"
    & git -C $SourceDir init
    if ($LASTEXITCODE -ne 0) { throw 'git init failed' }
    & git -C $SourceDir remote add origin $RepoUrl
    if ($LASTEXITCODE -ne 0) { throw 'git remote add failed' }
}
else {
    $remotes = & git -C $SourceDir remote
    if ($remotes -notcontains 'origin') {
        & git -C $SourceDir remote add origin $RepoUrl
        if ($LASTEXITCODE -ne 0) { throw 'git remote add failed' }
    }
}

$head = ''
try {
    $head = (& git -C $SourceDir rev-parse HEAD).Trim()
}
catch {
    $head = ''
}
if ($head -ne $Commit) {
    Write-Host "Checking out MAME $Commit"
    & git -C $SourceDir fetch --depth 1 origin $Commit
    if ($LASTEXITCODE -ne 0) { throw "git fetch of $Commit failed" }
    & git -C $SourceDir checkout --force FETCH_HEAD
    if ($LASTEXITCODE -ne 0) { throw 'git checkout failed' }
}

foreach ($rel in ($expected.Keys | Sort-Object)) {
    $built = Join-Path $SourceDir ($rel -replace '/', '\')
    $vendored = Join-Path $PatchRoot ($rel -replace '/', '\')
    if (-not (Test-Path $built)) {
        throw "Pinned MAME tree is missing $rel"
    }
    if (-not (Test-Path $vendored)) {
        throw "Repo patch component is missing $rel"
    }
    $builtHash = Get-Sha256 $built
    $vendoredHash = Get-Sha256 $vendored
    if ($builtHash -ne $expected[$rel] -or $vendoredHash -ne $expected[$rel]) {
        throw "Hash mismatch for $rel. Expected $($expected[$rel]), checkout $builtHash, repo $vendoredHash"
    }
}
Write-Host 'Vendored Firecore sources match the pinned MAME checkout.'

$builtExe = Join-Path $SourceDir 'galaga.exe'
if (-not $SkipBuild) {
    $msysSource = Convert-ToMsysPath $SourceDir
    Write-Host "Building Firecore MAME with $Jobs jobs. The first build can take a while."
    $command = "export PATH=/ucrt64/bin:/usr/bin:`$PATH; cd '$msysSource'; make -j$Jobs SOURCES=src/mame/sega/megadriv_firecore.cpp SUBTARGET=galaga REGENIE=1"
    & $Bash -lc $command
    if ($LASTEXITCODE -ne 0) {
        throw "MAME build failed with exit code $LASTEXITCODE"
    }
}

if (-not (Test-Path $builtExe)) {
    throw "Build finished without $builtExe"
}

New-Item -ItemType Directory -Force -Path $MameDir | Out-Null
if ((Test-Path $PlayExe) -and -not (Test-Path $OfficialExe) -and ((Get-Item $PlayExe).Length -eq $OfficialMameSize)) {
    Copy-Item $PlayExe $OfficialExe -Force
    Write-Host "Saved official MAME as $OfficialExe"
}
Copy-Item $builtExe $PlayExe -Force
Write-Host "Installed Firecore MAME at $PlayExe"
Write-Host 'Galaga and Star Trek launchers use this binary.'
