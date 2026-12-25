"""Read the embedded Galaga image from this cabinet's local Micro Player dump."""
from pathlib import Path
from zipfile import ZipFile
import sys

with ZipFile(Path(__file__).resolve().parents[1] / 'emulator/mame/roms/mygalag.zip') as archive:
    data = bytearray(archive.read('galaga_standup_s29al016d70tfi02_00012249.bin'))
data[::2], data[1::2] = data[1::2], data[::2]
if (data[0x15e000:0x15e008] != bytes.fromhex('0100000000006a28')
        or data[0x15e120:0x15e126] != b'GALAGA'
        or data[0x17b520:0x17b528] != b'GALAXIAN'):
    raise SystemExit('Unexpected Micro Player dump')
Path(sys.argv[1]).write_bytes(data[0x15e000:0x17b400])
