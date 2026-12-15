#!/bin/bash
# The readOS update that the console's "Update" menu item downloads and runs.
#
# Runs as root on the console, with:  $1 = the version on the card   $2 = the version in updates/latest
# It must take a card from ANY older version to $2, so keep older steps and guard each one by version.
# End with exit 0 only when everything worked: the console then records $2 as its version and restarts.
# Any other exit code leaves the card's version alone, so the update is offered again next time.
# After editing this file, refresh the checksum on line 2 of updates/latest (see BUILDING.md).

# 0.1.0 is the first release: nothing to do yet.
exit 0
