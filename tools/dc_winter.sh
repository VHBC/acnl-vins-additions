#!/bin/bash
# usage: tools/dc_winter.sh addr [addr...] -> work/dc/Winter/f_<entry>.c (ModuleWinter at 0xe00000, project work/ghidra_winter)
cd /c/Projects/acnl-outdoor-furniture
export JAVA_HOME="C:\\Program Files\\Java\\jdk-24"
"/c/Ghidra/support/analyzeHeadless.bat" 'C:\Projects\acnl-outdoor-furniture\work\ghidra_winter' winter -process Winter_00e00000.bin -noanalysis -readOnly -scriptPath 'C:\Projects\acnl-outdoor-furniture\tools\ghidra' -postScript Decomp.java 'C:\Projects\acnl-outdoor-furniture\work\dc\Winter' "$@" 2>&1 | grep -E 'ERROR|no function' | head -5
