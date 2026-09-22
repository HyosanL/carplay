# USB runner (diag build)

The diag build (`python mods/patch_screenoff.py --diag`) turns factory code **2582** into a way to
get information out of the monitor with a USB stick, and to run commands on it. Nothing here
changes normal behaviour; it only exists so we can *see* the device instead of guessing.

## What 2582 does

Enter **2582** at the factory "Enter password:" keypad, press OK. It starts one background job
(the UI does not freeze; give it ~30 s because it walks the filesystem). For **every mount point
that is actually mounted** (`/mnt/usbotg`, `/mnt/usb1`, `/mnt/extsd`) it:

1. copies `/tmp/t113.log` (from code 2580) and `/tmp/so.log` (screen-off stage markers);
2. writes **`t113_diag.txt`**: date, `/proc/mounts`, `/tmp` and `/mnt/extsd/temp` listings,
   whether `logcat` exists, every `*.mce` / `*.bin` / `*.img` over 20 kB anywhere on the device,
   backlight sysfs entries, `dmesg` tail, `ps`;
3. copies every stored **`*.mce`** between 20 kB and 2 MB to the stick (a real CAN/MCU firmware
   is ~70 kB; the 322 MB OTA junk is skipped) — this is how a stored copy of the running CAN
   firmware would come out;
4. if the stick has a file **`run.sh`**, runs it as root and writes its output to **`run.out`**.

If nothing appears on the stick, the stick is not mounted at any of the three paths.
Because 2582 is a factory code, a stick only runs `run.sh` when you deliberately enter it.
**This is diagnostic-only: do not ship the diag build as the everyday image.**

## What the protocol can and cannot give us

The SoC cannot read the CAN chip's flash: the only firmware traffic is enter / pull-frame-N /
done (verified in the 2410 CAN and MCU images). So the running `bm113-hd44` firmware can only
come from (a) a copy already stored on the SoC / SD card (step 3 above), (b) the seller, or
(c) an SWD read of the chip.

## Example `run.sh` files

Explore the shell environment (safe, read-only):

```sh
echo "== id"; id
echo "== bins"; ls /bin /sbin /usr/bin /system/bin 2>&1 | head -200
echo "== props"; getprop 2>&1 | head -200
echo "== net"; ifconfig -a 2>&1; ip addr 2>&1
echo "== tty"; ls -l /dev/tty* 2>&1
echo "== data"; ls -l /data 2>&1
```

Try to turn on ADB over Wi-Fi (unverified on this unit; not persistent, gone after reboot;
needs the monitor connected to the same Wi-Fi as the PC):

```sh
setprop service.adb.tcp.port 5555
setprop ctl.restart adbd || { stop adbd; start adbd; }
ifconfig wlan0 2>&1
```

then on the PC: `adb connect <the wlan0 address>:5555`.
