// After the Z80 blob is extracted, this script is unused by the 68k import.
// Kept as a placeholder for a second headless import of the sound program.
//@category Analysis

import ghidra.app.script.GhidraScript;

public class SetupZ80Blob extends GhidraScript {
	@Override
	public void run() throws Exception {
		disassemble(toAddr(0));
		createFunction(toAddr(0), "Z80_Reset");
	}
}
