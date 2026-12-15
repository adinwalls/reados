#!/bin/bash
# Rewrites updates/latest: line 1 = the version in VERSION, line 2 = the checksum of updates/update.sh.
# Run after changing either. Consoles are offered the update as soon as this reaches the main branch.
cd "$(dirname "$0")/.." || exit 1
printf '%s\n%s\n' "$(tr -d '\r\n ' < VERSION)" "$(sha256sum updates/update.sh | cut -d' ' -f1)" > updates/latest
cat updates/latest
