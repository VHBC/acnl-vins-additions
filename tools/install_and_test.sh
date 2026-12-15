#!/bin/bash
# usage: install_and_test.sh <seconds> [extra run_test args]   (env TOWN_FTR=n)
cd /c/Projects/acnl-outdoor-furniture
taskkill //F //IM azahar.exe > /dev/null 2>&1
python tools/build_mod.py | tail -1
M="$APPDATA/AzaharPlus/load/mods/0004000000198E00"
cp mod/code.ips "$M/code.ips"; cp mod/code.ips "$M/exefs/code.ips"
python -u tools/run_test.py "$@" > work/run_live.out 2>&1
