param([int]$Seconds = 60, [int]$StartAfter = 30, [byte]$Vk = 0x41)
Add-Type @"
using System; using System.Runtime.InteropServices;
public class K { [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte scan, uint flags, UIntPtr extra);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern uint MapVirtualKey(uint code, uint type); }
"@
Start-Sleep -Seconds $StartAfter
$end = (Get-Date).AddSeconds($Seconds)
while ((Get-Date) -lt $end) {
  $p = Get-Process azahar -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
  if (-not $p) { break }
  [K]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
  $sc = [byte][K]::MapVirtualKey($Vk, 0)
  [K]::keybd_event($Vk, $sc, 0, [UIntPtr]::Zero); Start-Sleep -Milliseconds 120
  [K]::keybd_event($Vk, $sc, 2, [UIntPtr]::Zero); Start-Sleep -Milliseconds 500
}
