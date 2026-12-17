#!/usr/bin/env python3
"""Make dArkOS's first-start setup switch the console off instead of restarting it.
Usage: firststart_poweroff.py <path to expandtoexfat.sh on the BOOT partition>

On the A10 mini V4 a restart hangs on a black screen until the power button is held; switching off and
on again always works. The setup restarts twice, so a new card showed two black screens. With this change
the console switches itself off twice and the screen says to turn it on again.
Exact-text replacement; stops without writing if dArkOS's script is not the one this was written for."""
import sys
MARK = "# readOS: switches off instead of restarting"
p = sys.argv[1]; s = open(p, newline="").read()
if MARK in s: print("   first-start setup already switches off"); sys.exit(0)
def rep(a, b, n):
    global s
    if s.count(a) != n: sys.exit(f"firststart_poweroff: expected {n} of {a!r}, found {s.count(a)}; nothing changed")
    s = s.replace(a, b)
rep("#!/bin/bash\n", "#!/bin/bash\n" + MARK + "\n", 1)
rep("EASYROMS partition expansion and conversion to exfat in process.  The device will now reboot to continue the process...",
    "Setting up the card.  The console will now switch off.  Turn it on again to continue.", 1)
rep("  sleep 5\n  sudo reboot\n", "  sleep 8\n  sudo poweroff\n  sleep 60\n", 1)
rep("Completed expansion of root filesystem and EASYROMS partition and conversion to exfat. The system will now reboot and load dArkOS.",
    "Setup finished.  The console will now switch off.  Turn it on again to start readOS.", 1)
rep("System will reboot and load dArkOS now.", "The console will now switch off.  Turn it on again to start readOS.", 1)
rep('  sudo rm -- "$0"\n  reboot\n', '  sudo rm -- "$0"\n  poweroff\n', 2)
rep("Firstboot setup of dArkOS", "First-start setup", 1)
if "reboot" in s: sys.exit("firststart_poweroff: a restart is still left in the script; nothing changed")
open(p, "w", newline="").write(s)
print("   first-start setup now switches off instead of restarting")
