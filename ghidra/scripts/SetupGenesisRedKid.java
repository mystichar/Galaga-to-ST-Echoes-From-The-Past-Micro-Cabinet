// Setup Genesis / DMC RedKid memory map and seed 68000 vectors.
//@category Analysis

import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.address.AddressSpace;
import ghidra.program.model.listing.Function;
import ghidra.program.model.mem.Memory;
import ghidra.program.model.mem.MemoryBlock;
import ghidra.program.model.symbol.SourceType;
import ghidra.program.model.symbol.SymbolTable;

public class SetupGenesisRedKid extends GhidraScript {

	@Override
	public void run() throws Exception {
		Memory memory = currentProgram.getMemory();
		AddressSpace space = currentProgram.getAddressFactory().getDefaultAddressSpace();

		MemoryBlock rom = memory.getBlock(space.getAddress(0));
		if (rom != null) {
			rom.setName("ROM");
			rom.setRead(true);
			rom.setWrite(false);
			rom.setExecute(true);
			rom.setComment("External NOR flash, word-swapped 68000 view");
		}

		createMmio(memory, space, "Z80_RAM", 0xA00000, 0x2000, true, false, "Z80 address space");
		createMmio(memory, space, "IO", 0xA10000, 0x20, true, false, "Genesis I/O / version / pads");
		createMmio(memory, space, "REDKID_GPIO", 0xA10104, 0x10, true, false, "RedKid GPIO / flash bank GPIOs");
		createMmio(memory, space, "Z80_BUS", 0xA11100, 0x02, true, false, "Z80 bus request");
		createMmio(memory, space, "Z80_RESET", 0xA11200, 0x02, true, false, "Z80 reset");
		createMmio(memory, space, "SSF2_MAPPER", 0xA130F0, 0x10, true, false, "SSF2-style mapper");
		createMmio(memory, space, "TMSS", 0xA14000, 0x04, true, false, "TMSS / SEGA identification");
		createMmio(memory, space, "REDKID_XREGS", 0xB00000, 0x100, true, false, "RedKid extended registers");
		createMmio(memory, space, "REDKID_SYSREGS", 0xB01000, 0x100, true, false, "RedKid system registers");
		createMmio(memory, space, "VDP", 0xC00000, 0x20, true, false, "VDP data/control/HV/PSG");
		createRam(memory, space, "RAM", 0xFF0000, 0x10000);

		labelMmio();
		seedVectors();
	}

	private void createMmio(Memory memory, AddressSpace space, String name, long start, long size,
			boolean write, boolean execute, String comment) throws Exception {
		Address addr = space.getAddress(start);
		if (memory.getBlock(addr) != null) {
			return;
		}
		MemoryBlock block = memory.createUninitializedBlock(name, addr, size, false);
		block.setRead(true);
		block.setWrite(write);
		block.setExecute(execute);
		block.setVolatile(true);
		block.setComment(comment);
	}

	private void createRam(Memory memory, AddressSpace space, String name, long start, long size)
			throws Exception {
		Address addr = space.getAddress(start);
		if (memory.getBlock(addr) != null) {
			return;
		}
		MemoryBlock block = memory.createUninitializedBlock(name, addr, size, false);
		block.setRead(true);
		block.setWrite(true);
		block.setExecute(true);
		block.setVolatile(false);
		block.setComment("68000 work RAM");
	}

	private void labelMmio() throws Exception {
		SymbolTable symbols = currentProgram.getSymbolTable();
		label(symbols, 0x000000, "REDKID_LATCH");
		label(symbols, 0xA00000, "Z80_RAM");
		label(symbols, 0xA04000, "YM2612");
		label(symbols, 0xA10000, "HW_VERSION");
		label(symbols, 0xA10003, "PAD1_DATA");
		label(symbols, 0xA10005, "PAD2_DATA");
		label(symbols, 0xA10007, "EXP_DATA");
		label(symbols, 0xA10009, "PAD1_CTRL");
		label(symbols, 0xA1000B, "PAD2_CTRL");
		label(symbols, 0xA10104, "GPIO_DATA");
		label(symbols, 0xA10106, "GPIO_DIR");
		label(symbols, 0xA11100, "Z80_BUSREQ");
		label(symbols, 0xA11200, "Z80_RESET");
		label(symbols, 0xA14000, "TMSS_SEGA");
		label(symbols, 0xB00000, "REDKID_XREGS");
		label(symbols, 0xB00010, "REDKID_XCFG");
		label(symbols, 0xB00018, "REDKID_PSG_FREQ");
		label(symbols, 0xB01000, "REDKID_SYSREGS");
		label(symbols, 0xB01008, "REDKID_SYS_B01008");
		label(symbols, 0xB01028, "REDKID_BANK_LOW");
		label(symbols, 0xB0102A, "REDKID_BANK_HIGH");
		label(symbols, 0xB01036, "REDKID_B01036");
		label(symbols, 0xB01038, "REDKID_TILE_WIDTH");
		label(symbols, 0xB01054, "REDKID_FM_FREQ");
		label(symbols, 0xB01055, "REDKID_FM_CLK");
		label(symbols, 0xC00000, "VDP_DATA");
		label(symbols, 0xC00004, "VDP_CTRL");
		label(symbols, 0xC00008, "VDP_HV");
		label(symbols, 0xC00011, "PSG");
		label(symbols, 0xFF0000, "RAM_BASE");
	}

	private void label(SymbolTable symbols, long addr, String name) throws Exception {
		Address a = toAddr(addr);
		if (currentProgram.getMemory().contains(a)) {
			symbols.createLabel(a, name, SourceType.USER_DEFINED);
		}
	}

	private void seedVectors() throws Exception {
		String[] names = new String[64];
		names[0] = "SSP";
		names[1] = "RESET";
		names[2] = "BUS_ERROR";
		names[3] = "ADDRESS_ERROR";
		names[4] = "ILLEGAL_INSTR";
		names[5] = "DIVIDE_BY_ZERO";
		names[6] = "CHK";
		names[7] = "TRAPV";
		names[8] = "PRIVILEGE";
		names[9] = "TRACE";
		names[10] = "LINE_A";
		names[11] = "LINE_F";
		names[24] = "SPURIOUS";
		names[25] = "IRQ1";
		names[26] = "IRQ2_EXT";
		names[27] = "IRQ3";
		names[28] = "IRQ4_HINT";
		names[29] = "IRQ5";
		names[30] = "IRQ6_VINT";
		names[31] = "IRQ7";

		for (int i = 0; i < 64; i++) {
			Address vec = toAddr(i * 4L);
			long target = currentProgram.getMemory().getInt(vec) & 0xFFFFFFFFL;
			String vname = names[i] != null ? names[i] : String.format("VEC_%02X", i);
			createLabel(vec, "VEC_" + vname, true, SourceType.USER_DEFINED);
			setEOLComment(vec, String.format("%s -> %08X", vname, target));

			if (i == 0) {
				continue;
			}
			if (target < 0x200 || target >= 0x200000 || (target & 1) != 0) {
				continue;
			}
			Address dest = toAddr(target);
			disassemble(dest);
			String fname = (i == 1) ? "Reset" : vname + "_Handler";
			Function existing = getFunctionAt(dest);
			if (existing == null) {
				createFunction(dest, fname);
			}
			createLabel(dest, fname, true, SourceType.USER_DEFINED);
		}

		disassemble(toAddr(0x200));
		if (getFunctionAt(toAddr(0x4A8)) == null) {
			disassemble(toAddr(0x4A8));
			createFunction(toAddr(0x4A8), "Main");
		}
	}
}
