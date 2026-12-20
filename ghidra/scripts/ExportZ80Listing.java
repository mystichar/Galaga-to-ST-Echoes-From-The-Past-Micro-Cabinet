//@category Analysis

import java.io.File;
import java.io.FileWriter;
import java.io.PrintWriter;

import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.listing.Listing;

public class ExportZ80Listing extends GhidraScript {
	@Override
	public void run() throws Exception {
		File outFile = new File(
				"C:\\Users\\harpe\\Documents\\GitHub\\Galaga-to-ST-Echoes-From-The-Past-Micro-Cabinet\\notes\\ghidra-export\\z80-boot-listing.txt");
		Listing listing = currentProgram.getListing();
		try (PrintWriter out = new PrintWriter(new FileWriter(outFile))) {
			Address addr = toAddr(0);
			Address end = currentProgram.getMaxAddress();
			while (addr != null && addr.compareTo(end) <= 0) {
				Instruction ins = listing.getInstructionAt(addr);
				if (ins != null) {
					out.printf("%s  %s%n", ins.getAddress(), ins.toString());
					addr = ins.getMaxAddress().next();
				}
				else {
					out.printf("%s  db %02X%n", addr, currentProgram.getMemory().getByte(addr) & 0xFF);
					addr = addr.next();
				}
			}
		}
	}
}
