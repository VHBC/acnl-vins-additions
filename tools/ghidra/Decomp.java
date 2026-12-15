// Decompile functions at the given addresses (or containing them) to an output directory.
// args: outDir addr [addr...]   ; addr prefixed with "x" also lists references TO that address; with "t": a Thumb
// function there (whatever Ghidra had decoded, as ARM or data, is cleared first; the project is opened read-only)
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import ghidra.program.model.lang.Register;
import java.math.BigInteger;
import java.io.*;

public class Decomp extends GhidraScript {
    public void run() throws Exception {
        String[] args = getScriptArgs();
        File outDir = new File(args[0]);
        outDir.mkdirs();
        DecompInterface di = new DecompInterface();
        di.openProgram(currentProgram);
        FunctionManager fm = currentProgram.getFunctionManager();
        for (int i = 1; i < args.length; i++) {
            String a = args[i];
            boolean xref = a.startsWith("x"), thumb = a.startsWith("t");
            if (xref || thumb) a = a.substring(1);
            Address addr = toAddr(Long.decode(a));
            if (thumb) {
                Function old = fm.getFunctionContaining(addr);
                if (old != null) removeFunction(old);
                Address end = addr.add(0x1000);
                clearListing(addr, end);
                Register tm = currentProgram.getProgramContext().getRegister("TMode");
                currentProgram.getProgramContext().setValue(tm, addr, end, BigInteger.ONE);
                disassemble(addr);
                createFunction(addr, null);
            }
            if (xref) {
                PrintWriter pw = new PrintWriter(new File(outDir, "xref_" + a + ".txt"));
                for (Reference r : getReferencesTo(addr)) {
                    Function f = fm.getFunctionContaining(r.getFromAddress());
                    pw.println(r.getFromAddress() + " " + r.getReferenceType() + " in " + (f == null ? "?" : f.getEntryPoint().toString()));
                }
                pw.close();
                continue;
            }
            Function f = fm.getFunctionContaining(addr);
            if (f == null) {
                disassemble(addr);
                f = createFunction(addr, null);
            }
            if (f == null) { println("no function at " + a); continue; }
            DecompileResults res = di.decompileFunction(f, 120, monitor);
            PrintWriter pw = new PrintWriter(new File(outDir, "f_" + f.getEntryPoint() + ".c"));
            pw.println("// entry " + f.getEntryPoint() + " size " + f.getBody().getNumAddresses() + " (requested " + a + ")");
            pw.print("// callers:");
            int n = 0;
            for (Reference r : getReferencesTo(f.getEntryPoint())) {
                if (n++ > 40) break;
                Function c = fm.getFunctionContaining(r.getFromAddress());
                pw.print(" " + r.getFromAddress() + (c == null ? "" : "(" + c.getEntryPoint() + ")"));
            }
            pw.println();
            if (res.decompileCompleted()) pw.println(res.getDecompiledFunction().getC());
            else pw.println("// DECOMPILE FAILED: " + res.getErrorMessage());
            pw.close();
        }
    }
}
