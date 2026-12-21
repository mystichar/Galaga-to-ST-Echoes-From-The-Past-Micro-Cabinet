# Analysis notes

Start with [galaga-micro-player-pro-re.md](galaga-micro-player-pro-re.md). The first Star Trek flash image is described in [star-trek-port.md](star-trek-port.md). Pause-screen controller labels are described in [star-trek-controller/pause-text-placement.md](star-trek-controller/pause-text-placement.md).

- `ghidra-export/`: Ghidra listings, xrefs, strings, Z80 boot listing
- `py-export/`: Capstone listings and layout scans

Open the Ghidra project at `ghidra/GalagaMPP` with JDK 21 from `tools/jdk-21.0.13.1+2`. The analyzed 68000 image is `firmware/galaga_standup.68k.bin`.
