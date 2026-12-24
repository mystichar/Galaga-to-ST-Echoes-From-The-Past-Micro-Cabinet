#Requires -Version 5.1
<#
.SYNOPSIS
  Package the local Galaga firmware dumps. The Firecore MAME play binary is built by tools\build_firecore_mame.ps1.
#>
[CmdletBinding()]
param(
    [switch]$ForceDownload
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$EmuRoot = Join-Path $Root 'emulator'
$MameDir = Join-Path $EmuRoot 'mame'
$RomsDir = Join-Path $MameDir 'roms'
$Installer = Join-Path $EmuRoot 'mame0289b_x64.exe'
$MameExe = Join-Path $MameDir 'mame.exe'
$OfficialMameExe = Join-Path $MameDir 'mame0289.exe'
$ExpectedSha256 = 'A1AA7912168C9D1B05E611906BC21B8B9BE3935822AEAD36D12A1DA363150B7D'
$DownloadUrl = 'https://github.com/mamedev/mame/releases/download/mame0289/mame0289b_x64.exe'
$OfficialMameSize = 316431360

function Get-Sha256([string]$Path) {
    return (Get-FileHash -Algorithm SHA256 -Path $Path).Hash.ToUpperInvariant()
}

New-Item -ItemType Directory -Force -Path $EmuRoot, $MameDir, $RomsDir | Out-Null

$playMameExists = Test-Path $MameExe
$playMameIsOfficial = $playMameExists -and ((Get-Item $MameExe).Length -eq $OfficialMameSize)
$keepFirecoreBuild = $playMameExists -and -not $playMameIsOfficial

if (-not $playMameExists) {
    throw "Firecore MAME was not found at $MameExe. Build it with: powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\build_firecore_mame.ps1"
}

if ($ForceDownload) {
    $needDownload = $ForceDownload -or -not (Test-Path $Installer)
    if (-not $needDownload) {
        $needDownload = (Get-Sha256 $Installer) -ne $ExpectedSha256
    }
    if ($needDownload) {
        Write-Host "Downloading official MAME 0.289 from GitHub..."
        Invoke-WebRequest -Uri $DownloadUrl -OutFile $Installer -UseBasicParsing
    }
    $hash = Get-Sha256 $Installer
    if ($hash -ne $ExpectedSha256) {
        throw "MAME installer SHA-256 mismatch. Expected $ExpectedSha256, got $hash"
    }

    if ($keepFirecoreBuild) {
        $officialExtract = Join-Path $EmuRoot 'mame0289-extract'
        if (Test-Path $officialExtract) {
            Remove-Item $officialExtract -Recurse -Force
        }
        New-Item -ItemType Directory -Force -Path $officialExtract | Out-Null
        Write-Host "Extracting official MAME 0.289 beside the Firecore play binary"
        $proc = Start-Process -FilePath $Installer -ArgumentList @("-o$officialExtract", '-y') -Wait -PassThru -NoNewWindow
        $extracted = Join-Path $officialExtract 'mame.exe'
        if ($proc.ExitCode -ne 0 -or -not (Test-Path $extracted)) {
            throw "MAME extraction failed with exit code $($proc.ExitCode)"
        }
        Copy-Item $extracted $OfficialMameExe -Force
        Remove-Item $officialExtract -Recurse -Force
        Write-Host "Kept Firecore play binary at $MameExe"
    }
    else {
        Write-Host "Extracting MAME into $MameDir"
        $proc = Start-Process -FilePath $Installer -ArgumentList @("-o$MameDir", '-y') -Wait -PassThru -NoNewWindow
        if ($proc.ExitCode -ne 0 -or -not (Test-Path $MameExe)) {
            throw "MAME extraction failed with exit code $($proc.ExitCode)"
        }
        Copy-Item $MameExe $OfficialMameExe -Force
    }
}

$sym = Join-Path $MameDir 'mame.sym'
if (Test-Path $sym) {
    Remove-Item $sym -Force
}

$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) {
    throw 'Python is required to package the firmware dumps into MAME ROM zips.'
}

$packager = @'
import hashlib, pathlib, zipfile, zlib, sys

root = pathlib.Path(sys.argv[1])
roms = pathlib.Path(sys.argv[2])
roms.mkdir(parents=True, exist_ok=True)

def sha1(data):
    return hashlib.sha1(data).hexdigest()

def crc32(data):
    return zlib.crc32(data) & 0xffffffff

def write_zip(zip_path, inner_name, data):
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(inner_name, data)
    print(f"wrote {zip_path.name} ({len(data)} bytes)")

parent_name = "galaga_standup_s29al016d70tfi02_00012249.bin"
parent_sha1 = "8f6a54e5a8ee55e7a6cae3e72b8e70c4eee2c1ef"
parent_crc = 0x8F3D2E05
parent_size = 2097152

candidates = [
    root / "My Dump" / "Flash_S29AL016D70TFI02@TSOP48.BIN",
    root / "My Dump" / "Default_S29AL016D70TFI02@TSOP48.BIN",
    root / "firmware" / parent_name,
]
parent = None
for path in candidates:
    if path.is_file():
        data = path.read_bytes()
        if len(data) == parent_size and sha1(data) == parent_sha1 and crc32(data) == parent_crc:
            parent = data
            print(f"using Micro Player dump {path}")
            break
        print(f"skipping {path}: hash/size mismatch")

src_zip = root / "Source Flash" / "mygalag.zip"
if parent is None and src_zip.is_file():
    with zipfile.ZipFile(src_zip) as zf:
        data = zf.read(parent_name)
    if len(data) == parent_size and sha1(data) == parent_sha1 and crc32(data) == parent_crc:
        parent = data
        print(f"using Micro Player dump from {src_zip}")

if parent is None:
    raise SystemExit("No verified Galaga Micro Player Pro dump found.")

write_zip(roms / "mygalag.zip", parent_name, parent)

clones = [
    ("mygalaga.zip", "mygalaga/galaga_s29jl032h70tfi01_0001227e.bin",
     "galaga_s29jl032h70tfi01_0001227e.bin", 4194304,
     "0938afa8e92a8c77b4fb86e0ec044fbb2b572570", 0xE775089A),
    ("mygalagb.zip", "mygalagb/s29gl032n90tfi03.u2",
     "s29gl032n90tfi03.u2", 4194304,
     "55abc30f1502ccdb5b2f3a85b23f7762df3f63c9", 0xB59A22FB),
]
if src_zip.is_file():
    with zipfile.ZipFile(src_zip) as zf:
        names = set(zf.namelist())
        for zip_name, inner, out_name, size, expect_sha1, expect_crc in clones:
            if inner not in names:
                print(f"clone dump missing from merged set: {inner}")
                continue
            data = zf.read(inner)
            if len(data) != size or sha1(data) != expect_sha1 or crc32(data) != expect_crc:
                raise SystemExit(f"clone dump failed hash check: {inner}")
            write_zip(roms / zip_name, out_name, data)
else:
    print("Source Flash/mygalag.zip not found; Pocket/Pixel clone sets were not packaged.")
'@

$packagerPath = Join-Path $env:TEMP 'pack_galaga_roms.py'
Set-Content -Path $packagerPath -Value $packager -Encoding UTF8
& python $packagerPath $Root $RomsDir
if ($LASTEXITCODE -ne 0) {
    throw "ROM packaging failed with exit code $LASTEXITCODE"
}

Write-Host 'Verifying ROM sets with MAME...'
Push-Location $MameDir
try {
    & $MameExe -rompath $RomsDir -verifyroms mygalag
    if ($LASTEXITCODE -ne 0) { throw 'mygalag ROM verification failed' }
    if (Test-Path (Join-Path $RomsDir 'mygalaga.zip')) {
        & $MameExe -rompath $RomsDir -verifyroms mygalaga
        if ($LASTEXITCODE -ne 0) { throw 'mygalaga ROM verification failed' }
    }
    if (Test-Path (Join-Path $RomsDir 'mygalagb.zip')) {
        & $MameExe -rompath $RomsDir -verifyroms mygalagb
        if ($LASTEXITCODE -ne 0) { throw 'mygalagb ROM verification failed' }
    }
}
finally {
    Pop-Location
}

Write-Host "Emulator ready: $MameExe"
