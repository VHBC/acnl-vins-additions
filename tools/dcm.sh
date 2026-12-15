#!/bin/bash
# usage: tools/dcm.sh <Indoor_00b08000.bin|Ftr_00b99000.bin> addr [addr...]  -> work/dc/Indoor|Ftr/f_<entry>.c
cd /c/Projects/acnl-outdoor-furniture
prog=$1; shift
L=work/ghidra.lockdir; n=0
until mkdir "$L" 2>/dev/null; do sleep 3; n=$((n+1)); [ $n -gt 400 ] && { echo "lock timeout"; exit 1; }; done
trap 'rmdir "$L" 2>/dev/null' EXIT
log=work/dc_last.$$.log
out='C:\Projects\acnl-outdoor-furniture\work\dc\'"${prog%%_*}"
for try in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
  "/c/Ghidra/support/analyzeHeadless.bat" 'C:\Projects\acnl-outdoor-furniture\work\ghidra' acnl -process "$prog" -noanalysis -readOnly -scriptPath 'C:\Projects\acnl-outdoor-furniture\tools\ghidra' -postScript Decomp.java "$out" "$@" > "$log" 2>&1
  grep -q -i -E 'LockException|Unable to lock|locked by|already open' "$log" || break
  sleep 15
done
grep -E 'ERROR|no function|Exception' "$log" | grep -v -i 'repair' | head -5
rm -f "$log"
