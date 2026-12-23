# readOS installer card for the GKD 350H Ultra. The handheld's own bootloader runs this before its
# built-in storage whenever the card is in the slot.
# It starts the handheld's own firmware from the built-in storage exactly as the firmware's boot script does,
# with one addition: a small start-up add-on from this card (reados/initrd.uimg) that has the firmware run
# reados/install.sh once it is up. Nothing on the built-in storage's boot partition is changed.
# If a file is missing the script ends and the handheld starts normally.
setenv reados_card "${devtype} ${devnum}:${distro_bootpart}"
#DEBUG fatwrite ${reados_card} ${scriptaddr} MARK0 10
setenv reados_rot 0
if test "${hdmi_detect}" = "1"; then
	setenv reados_dtb rk3576-gkd-atom-hdmi.dtb
elif test "${hdmi_detect}" = "2"; then
	setenv reados_dtb rk3576-gkd-atom-usbdp.dtb
else
	setenv reados_dtb rk3576-gkd-atom.dtb
	setenv reados_rot 3
fi
setenv bootargs "fbcon=rotate:${reados_rot} console=/dev/ttyFIQ0 quiet ssh consoleblank=0 systemd.show_status=1 loglevel=7 net.iframes=0 rdinit=/reados-init"

if load mmc 0:1 ${kernel_addr_r} Image; then
#DEBUG fatwrite ${reados_card} ${scriptaddr} MARK1 10
	if load mmc 0:1 ${fdt_addr_r} ${reados_dtb}; then
#DEBUG fatwrite ${reados_card} ${scriptaddr} MARK2 10
		if load ${reados_card} ${ramdisk_addr_r} reados/initrd.uimg; then
#DEBUG fatwrite ${reados_card} ${scriptaddr} MARK3 10
			booti ${kernel_addr_r} ${ramdisk_addr_r} ${fdt_addr_r}
		fi
	fi
fi
echo "readOS card: a file is missing; starting normally"
