#!/bin/bash
# usage: tools/dc.sh addr [addr...]   -> writes work/dc/f_<entry>.c ; "xADDR" writes xrefs (work/dc/xref_ADDR.txt)
# Main executable (acnl_code.elf). Serialised with a lock: only one Ghidra process can open the project.
cd /c/Projects/acnl-outdoor-furniture
L=work/ghidra.lockdir; n=0
until mkdir "$L" 2>/dev/null; do sleep 3; n=$((n+1)); [ $n -gt 400 ] && { echo "lock timeout"; exit 1; }; done
trap 'rmdir "$L" 2>/dev/null' EXIT
log=work/dc_last.$$.log
for try in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
  "/c/Ghidra/support/analyzeHeadless.bat" 'C:\Projects\acnl-outdoor-furniture\work\ghidra' acnl -process acnl_code.elf -noanalysis -readOnly -scriptPath 'C:\Projects\acnl-outdoor-furniture\tools\ghidra' -postScript Decomp.java 'C:\Projects\acnl-outdoor-furniture\work\dc' "$@" > "$log" 2>&1
  grep -q -i -E 'LockException|Unable to lock|locked by|already open' "$log" || break
  sleep 15
done
grep -E 'ERROR|no function|Exception' "$log" | grep -v -i 'repair' | head -5
rm -f "$log"
