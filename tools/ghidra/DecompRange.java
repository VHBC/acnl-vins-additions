// Decompile every function whose entry lies in [start, end) to outDir/f_<entry>.c
// args: outDir start end [start end ...]
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.io.*;

public class DecompRange extends GhidraScript {
    public void run() throws Exception {
        String[] args = getScriptArgs();
        File outDir = new File(args[0]);
        outDir.mkdirs();
        DecompInterface di = new DecompInterface();
        di.openProgram(currentProgram);
        FunctionManager fm = currentProgram.getFunctionManager();
        int n = 0;
        for (int i = 1; i + 1 < args.length; i += 2) {
            Address s = toAddr(Long.decode(args[i])), e = toAddr(Long.decode(args[i + 1]));
            FunctionIterator it = fm.getFunctions(s, true);
            while (it.hasNext()) {
                Function f = it.next();
                if (f.getEntryPoint().compareTo(e) >= 0) break;
                File out = new File(outDir, "f_" + f.getEntryPoint() + ".c");
                if (out.exists()) continue;
                DecompileResults res = di.decompileFunction(f, 60, monitor);
                PrintWriter pw = new PrintWriter(out);
                pw.println("// entry " + f.getEntryPoint() + " size " + f.getBody().getNumAddresses());
                pw.print("// callers:");
                int c = 0;
                for (Reference r : getReferencesTo(f.getEntryPoint())) {
                    if (c++ > 30) break;
                    Function cf = fm.getFunctionContaining(r.getFromAddress());
                    pw.print(" " + r.getFromAddress() + (cf == null ? "" : "(" + cf.getEntryPoint() + ")"));
                }
                pw.println();
                pw.println(res.decompileCompleted() ? res.getDecompiledFunction().getC() : "// DECOMPILE FAILED: " + res.getErrorMessage());
                pw.close();
                n++;
            }
        }
        println("decompiled " + n + " functions");
    }
}
