// Export boot listing, hardware xrefs, functions, and strings for notes.
//@category Analysis

import java.io.File;
import java.io.FileWriter;
import java.io.PrintWriter;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Data;
import ghidra.program.model.listing.DataIterator;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.FunctionIterator;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.listing.InstructionIterator;
import ghidra.program.model.listing.Listing;
import ghidra.program.model.mem.Memory;
import ghidra.program.model.scalar.Scalar;
import ghidra.program.model.symbol.Reference;
import ghidra.program.model.symbol.ReferenceIterator;
import ghidra.program.model.symbol.ReferenceManager;

public class ExportRedKidAnalysis extends GhidraScript {

	private static final String OUT_DIR =
			"C:\\Users\\harpe\\Documents\\GitHub\\Galaga-to-ST-Echoes-From-The-Past-Micro-Cabinet\\notes\\ghidra-export";

	@Override
	public void run() throws Exception {
		File dir = new File(OUT_DIR);
		dir.mkdirs();

		dumpListing(new File(dir, "boot-listing.txt"), 0x000200, 0x0004A8);
		dumpListing(new File(dir, "main-listing.txt"), 0x0004A8, 0x000800);
		dumpListing(new File(dir, "handlers-listing.txt"), 0x000398, 0x0004A8);
		dumpFunctions(new File(dir, "functions.txt"));
		dumpHardwareXrefs(new File(dir, "hardware-xrefs.txt"));
		dumpImmediateScan(new File(dir, "immediate-scan.txt"));
		dumpStrings(new File(dir, "strings.txt"));
		dumpVdpModeWrites(new File(dir, "vdp-mode-writes.txt"));
		dumpPaddingXrefs(new File(dir, "padding-xrefs.txt"));
		extractZ80Blob(new File(dir, "z80-blob.bin"), new File(dir, "z80-copy-context.txt"));
	}

	private void dumpListing(File file, long start, long end) throws Exception {
		Listing listing = currentProgram.getListing();
		try (PrintWriter out = new PrintWriter(new FileWriter(file))) {
			Address addr = toAddr(start);
			Address stop = toAddr(end);
			while (addr != null && addr.compareTo(stop) < 0) {
				Instruction ins = listing.getInstructionAt(addr);
				if (ins != null) {
					out.printf("%s  %s%n", ins.getAddress(), ins.toString());
					addr = ins.getMaxAddress().next();
				}
				else {
					out.printf("%s  %02X%n", addr, currentProgram.getMemory().getByte(addr) & 0xFF);
					addr = addr.next();
				}
			}
		}
	}

	private void dumpFunctions(File file) throws Exception {
		try (PrintWriter out = new PrintWriter(new FileWriter(file))) {
			FunctionIterator it = currentProgram.getFunctionManager().getFunctions(true);
			int count = 0;
			while (it.hasNext()) {
				Function f = it.next();
				out.printf("%s  %s  size=%d%n", f.getEntryPoint(), f.getName(), f.getBody().getNumAddresses());
				count++;
			}
			out.printf("%nTotal functions: %d%n", count);
		}
	}

	private void dumpHardwareXrefs(File file) throws Exception {
		long[] ranges = {
				0x000000, 0x000001,
				0xA00000, 0xA0FFFF,
				0xA10000, 0xA1001F,
				0xA10100, 0xA1011F,
				0xA11100, 0xA11201,
				0xA13000, 0xA141FF,
				0xB00000, 0xB000FF,
				0xB01000, 0xB010FF,
				0xC00000, 0xC0001F
		};
		ReferenceManager refs = currentProgram.getReferenceManager();
		try (PrintWriter out = new PrintWriter(new FileWriter(file))) {
			for (int r = 0; r < ranges.length; r += 2) {
				for (long a = ranges[r]; a <= ranges[r + 1]; a++) {
					Address target = toAddr(a);
					ReferenceIterator it = refs.getReferencesTo(target);
					boolean header = false;
					while (it.hasNext()) {
						Reference ref = it.next();
						if (!header) {
							out.printf("%n== %s ==%n", target);
							header = true;
						}
						Instruction ins = currentProgram.getListing().getInstructionAt(ref.getFromAddress());
						String text = ins != null ? ins.toString() : "";
						out.printf("  %s  %s  %s%n", ref.getFromAddress(), ref.getReferenceType(), text);
					}
				}
			}
		}
	}

	private void dumpImmediateScan(File file) throws Exception {
		Map<Long, List<String>> hits = new TreeMap<>();
		InstructionIterator it = currentProgram.getListing().getInstructions(true);
		while (it.hasNext()) {
			Instruction ins = it.next();
			int n = ins.getNumOperands();
			for (int i = 0; i < n; i++) {
				Object[] objs = ins.getOpObjects(i);
				for (Object obj : objs) {
					Long value = null;
					if (obj instanceof Address) {
						value = ((Address) obj).getOffset();
					}
					else if (obj instanceof Scalar) {
						value = ((Scalar) obj).getUnsignedValue();
					}
					if (value == null) {
						continue;
					}
					long v = value.longValue();
					boolean interesting =
							v == 0 ||
							(v >= 0xA00000 && v <= 0xA0FFFF) ||
							(v >= 0xA10000 && v <= 0xA141FF) ||
							(v >= 0xB00000 && v <= 0xB010FF) ||
							(v >= 0xC00000 && v <= 0xC0001F) ||
							(v >= 0xFF0000 && v <= 0xFFFFFF);
					if (interesting) {
						hits.computeIfAbsent(v, k -> new ArrayList<>())
								.add(ins.getAddress() + "  " + ins.toString());
					}
				}
			}
		}
		try (PrintWriter out = new PrintWriter(new FileWriter(file))) {
			for (Map.Entry<Long, List<String>> e : hits.entrySet()) {
				out.printf("%n== %06X (%d) ==%n", e.getKey(), e.getValue().size());
				for (String line : e.getValue()) {
					out.println("  " + line);
				}
			}
		}
	}

	private void dumpStrings(File file) throws Exception {
		try (PrintWriter out = new PrintWriter(new FileWriter(file))) {
			DataIterator it = currentProgram.getListing().getDefinedData(true);
			while (it.hasNext()) {
				Data data = it.next();
				if (data.hasStringValue()) {
					out.printf("%s  %s%n", data.getAddress(), data.getDefaultValueRepresentation());
				}
			}
			// Raw ASCII scan as backup
			out.println();
			out.println("== raw ASCII runs >= 6 ==");
			Memory mem = currentProgram.getMemory();
			byte[] buf = new byte[0x200000];
			mem.getBytes(toAddr(0), buf);
			int start = -1;
			for (int i = 0; i <= buf.length; i++) {
				boolean printable = i < buf.length && buf[i] >= 0x20 && buf[i] <= 0x7E;
				if (printable) {
					if (start < 0) {
						start = i;
					}
				}
				else if (start >= 0) {
					int len = i - start;
					if (len >= 6) {
						out.printf("%06X  %s%n", start, new String(buf, start, len));
					}
					start = -1;
				}
			}
		}
	}

	private void dumpVdpModeWrites(File file) throws Exception {
		try (PrintWriter out = new PrintWriter(new FileWriter(file))) {
			InstructionIterator it = currentProgram.getListing().getInstructions(true);
			while (it.hasNext()) {
				Instruction ins = it.next();
				String text = ins.toString();
				if (text.contains("C00004") || text.contains("VDP_CTRL") || text.contains("0x8c")
						|| text.contains("0x8C") || text.contains("0x81") || text.contains("0x80")) {
					if (text.toLowerCase().contains("c00004") || text.contains("VDP_CTRL")
							|| text.contains("#0x8") || text.contains("#0x80") || text.contains("#0x81")
							|| text.contains("#0x8c") || text.contains("#0x8C")) {
						out.printf("%s  %s%n", ins.getAddress(), text);
					}
				}
				for (int i = 0; i < ins.getNumOperands(); i++) {
					for (Object obj : ins.getOpObjects(i)) {
						if (obj instanceof Scalar) {
							long v = ((Scalar) obj).getUnsignedValue();
							if (v == 0x8C81 || v == 0x8C00 || v == 0x8C89 || v == 0x8C01 || v == 0x8134
									|| v == 0x8174 || v == 0x8B00 || v == 0x8B03) {
								out.printf("%s  IMM %04X  %s%n", ins.getAddress(), v, text);
							}
						}
					}
				}
			}
		}
	}

	private void dumpPaddingXrefs(File file) throws Exception {
		long[][] regions = {
				{ 0x01A7D8, 0x0233DA },
				{ 0x130000, 0x15E000 },
				{ 0x16E48E, 0x176000 },
				{ 0x18B18C, 0x200000 }
		};
		ReferenceManager refs = currentProgram.getReferenceManager();
		try (PrintWriter out = new PrintWriter(new FileWriter(file))) {
			for (long[] region : regions) {
				out.printf("%n== region %06X-%06X ==%n", region[0], region[1]);
				int hits = 0;
				for (long a = region[0]; a < region[1]; a++) {
					ReferenceIterator it = refs.getReferencesTo(toAddr(a));
					while (it.hasNext()) {
						Reference ref = it.next();
						Instruction ins = currentProgram.getListing().getInstructionAt(ref.getFromAddress());
						out.printf("  to %06X from %s %s %s%n", a, ref.getFromAddress(),
								ref.getReferenceType(), ins != null ? ins.toString() : "");
						hits++;
					}
				}
				out.printf("xref count: %d%n", hits);
			}
		}
	}

	private void extractZ80Blob(File blobFile, File contextFile) throws Exception {
		// Locate the common Genesis boot copy: a length around 226 bytes was reported.
		// Search for the copy loop destination A00000 and dump nearby ROM source if found.
		try (PrintWriter out = new PrintWriter(new FileWriter(contextFile))) {
			InstructionIterator it = currentProgram.getListing().getInstructions(true);
			while (it.hasNext()) {
				Instruction ins = it.next();
				String text = ins.toString();
				if (text.contains("A00000") || text.contains("Z80_RAM") || text.contains("0xe2")
						|| text.contains("0xE2") || text.contains("#0xe2")) {
					out.printf("%s  %s%n", ins.getAddress(), text);
				}
			}
		}

		// Heuristic: Genesis boot typically copies from a PC-relative table after VDP init.
		// Dump 512 bytes starting at the first occurrence of a likely Z80 reset stub F3 ED 56.
		Memory mem = currentProgram.getMemory();
		byte[] buf = new byte[0x200000];
		mem.getBytes(toAddr(0), buf);
		int found = -1;
		for (int i = 0; i < buf.length - 8; i++) {
			if ((buf[i] & 0xFF) == 0xF3 && (buf[i + 1] & 0xFF) == 0xED && (buf[i + 2] & 0xFF) == 0x56) {
				found = i;
				break;
			}
		}
		if (found >= 0) {
			byte[] blob = new byte[512];
			System.arraycopy(buf, found, blob, 0, Math.min(512, buf.length - found));
			java.nio.file.Files.write(blobFile.toPath(), blob);
			try (PrintWriter out = new PrintWriter(new FileWriter(contextFile, true))) {
				out.printf("%nZ80 stub F3 ED 56 found at %06X%n", found);
			}
		}
	}
}
