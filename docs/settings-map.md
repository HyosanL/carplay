# Settings, codes & the menu tree

What the app's settings system looks like: the factory keypad codes, what each
Settings panel holds, the 18 FactoryConfig items in this build, and the
`/data/zkapp.cfg` keys behind them.

**Source** — `references/ext_ui/lib/libzkgui.so` (community "User Configurated"
build). Codes live in `.rodata` at `0x2c7594` and are checked in `.text` at
`0x1c7420` and `0x1c80c0`; config keys are near `0x2c75c4`; the MCU-mirror writer
is `0x1c5cdc`. FactoryConfig and EasyUI.cfg are from the packed image.

---

## 1. Factory keypad codes

Typed at the **Enter password:** prompt. Reach it from **Home → page 2 →
Settings → Factory** (the version/OTA screen has a second hidden entry to the
same keypad — same handler). Hard-coded in `libzkgui.so`; this build's
FactoryConfig no longer carries the old `FactoryPassword` field.

| Code    | What it does | Reversible |
|---------|--------------|------------|
| `1314`  | **Standard factory menu.** Sets the "authenticated" flag and opens the Car Setup / reverse / door / units list — the `mcu_items` in §3. The everyday code. | yes — just don't Save |
| `0000`  | Reveals hidden engineering panel A (raw widget group) over the same list. | yes |
| `88888` | Reveals hidden engineering panel B. | yes |
| `66666` | Reveals hidden engineering panel C. | yes |
| `8866`  | Import `FactoryConfig_<brand>113_05.xml` from a USB stick (`/mnt/usb1`, `/mnt/usbotg`, `/mnt/extsd`) into `/data`. Brand chosen by `ui_select`: **0 → TK/BMW**, 1 → AD/Audi, 2 → BZ/Benz. | overwrites config |
| `6789`  | **Factory reset.** `rm -rf /data/*` (the factory-list screen limits it to `/data/zkapp.cfg`), then regenerates defaults from FactoryConfig. Wipes wallpaper, paired Bluetooth, Wi-Fi, touch calibration, every setting. | destructive |
| `2580`  | Start log capture → `logcat -v time > /tmp/t113.log`. | diagnostic |
| `2582`  | Copy `/tmp/t113.log` to a USB stick at `/mnt/usbotg`; 5 s later `sync()`. **No on-screen feedback.** | diagnostic |

> **2580 / 2582 caveats (RE'd 2026-09-20; user reported neither produced a log).** The keypad
> and OK path are **known to work on the device**: the user confirms `0000` and `66666` (same
> compare chain, a few checks before 2580) open their panels. So the 2580/2582 handlers *are*
> reached and their `system()` calls run; the failure is in the shell commands (mount point,
> `logcat`, `cp`), not in the code. The
> compare chain is reached from both the on-screen OK button
> (`factoryActivity::onButtonClick_OkButton`) and an iDrive-key path, with **no length or
> state gating**. 2580 spawns a thread that runs `system("logcat -v time > /tmp/t113.log")`;
> 2582 runs `system("cp /tmp/t113.log /mnt/usbotg/")` and starts a 5 s timer whose only job
> is `sync()` (factoryActivity::onTimer id 0x1c -- there is **no toast**; an earlier version of
> this note said there was). Both go through `system()` and show nothing, so they **fail silently** if (a) no `logcat`
> binary is on the rootfs (the shell still creates an empty `/tmp/t113.log`), or (b) the
> stick is not mounted at `/mnt/usbotg`. Every other USB feature (bg_custom.png,
> FactoryConfig import, `.img`/`.mce` update) tries `/mnt/extsd`, `/mnt/usb1` **and**
> `/mnt/usbotg`; 2582 alone hard-codes `usbotg`, so a stick on the port that mounts as
> `usb1` gets nothing.

> **2603 diagnostic image:** `mods/patch_logrunner.py` redirects both commands without
> changing the screen-off hook or menu code. 2580 records whether `logcat` exists and
> starts capture when it does; 2582 writes `t113_diag.txt` to every mounted USB/SD
> location and includes the 2580 status, mount list, `logcat` availability, and system
> details. On the known 2603 rootfs there is no `logcat` binary, so expect a clear
> `ERROR: logcat unavailable` in the report rather than a `t113.log` capture. Allow up
> to 30 seconds after 2582, then look for `t113_diag.txt` at the USB root.

Once you're **inside** the factory menu, no code is needed for the on-screen
tools: `adb开关` (ADB on/off), `查看内存` (free-RAM readout), image adjust
(luminance / contrast / saturation / hue + Reset), Factory-file update
(Start / Close / Reboot).

---

## 2. Menu tree

`[key]` marks the `/data/zkapp.cfg` key each control writes.

### Settings  (Home → page 2)

| Panel | Contents | Keys |
|---|---|---|
| **Display** (`set_light`) | auto day/night switch · daytime light level · night light level (near / far sensor) | `is_auto_bright_switch` `daytime_light_num` `night_light_num` `set_light` |
| **Brightness** | manual slider 0–100 · Automatic Brightness · separate daytime / nighttime sliders | `brightness` |
| **Volume** | per source, 0–40: Multimedia · Bluetooth · Reverse · Navigation | `car_volume` `telephone_volume` `reverse_volume` `navigation_volume` `call_vol_key` |
| **EQ / Sound** (`eq.ftu`) | Bass · Middle · Treble, 0–24 · style: Standard / Fashion / Classical / Jazz / User | `bass_volume` `alto_volume` `high_volume` `eq_style` `eq_menu` |
| **Style / Wallpaper** (`bg.ftu`) | 6 slots; slot 6 = Customer, imports `/mnt/usb1/bg_custom.png` → `/data/bg_custom.png` | `screen_bg` |
| **Language** | 15 languages (`tr/*.json`) | `language_select` `set_language` |
| **Date & Time** | Y / M / D / H / Min pickers · 24H / 12H · time-sync toggle | `set_date` `hour_mode` `is_time_switch` `stamp` |
| **Reverse / Parking** (`backcarwindow.ftu`) | radar display · guideline (track) display · reverse full-screen · turn-signal→camera · radar→camera · exit delay 0–20 s | `radar_display_switch` `track_display_switch` `back_display_switch` `left_right_back_switch` `radar_back_switch` `back_exit_time` |
| **Screen adjust** (`linkDisplayAdjust.ftu`) | nudge the CarPlay / Android Auto image U / D / L / R + OK | `auto_link_full_screen` |
| **Bluetooth settings** (`btsetting.ftu`) | BT on/off · auto-connect · device name · PIN · BT-music play mode | `bt_power_key` `is_bt_transmit_auto_connect_switch` `music_play_mode_key` |
| **Wi-Fi** (`wifisetting.ftu`) | scan / connect; the QWERTY keypad here is the Wi-Fi password entry | `wifi_password` |
| **Firmware / version panel** | buttons: McuUpdate · CarDisplayUpdate (107) · CanUpdate · Factory · Reboot · OTA · Screen adjust. Readouts: System / App / Mcu / Car / Canbus versions | — |
| **OTA** | Wi-Fi download of the app `.img` only — the `.mce` links are dead (see `daynight-findings.md §4e`) | — |

### Factory  (code `1314`)

| Panel | Contents | Keys |
|---|---|---|
| **Car Setup + 17 more** | the `mcu_items` list — §3 | — |
| **UI select** | BMW / Audi / Benz skin | `ui_select` |
| **ADB toggle · Free-RAM readout** | `adb开关` · `查看内存` | — |
| **Image adjust** | Luminance · Contrast · Saturation · Hue (default 20) + Reset | `luminance_num` `contrast_num` `saturation_num` `hue_num` |
| **Factory-file update** | Start / Close / Reboot — applies a FactoryConfig XML from USB | — |
| **Save / Cancel** | nothing is written until you confirm Save | — |

---

## 3. FactoryConfig items — this build

`/data/FactoryConfig_TK113_05.xml` · 18 items, all under `<mcu_items>`. Changing
one rewrites the MCU block of `zkapp.cfg` and sends `import_param` to the
co-processor. **Current selection in bold.** `<select>` is an index into the
option list.

| ID  | Item | `title-string` | Options |
|-----|------|----------------|---------|
| 100 | Car Setup | `CarSetup` | 17 BMW 3 8.8 · E60 CCC big · ID6 6.5 · ID6 8.8 · 17 BMW 3 6.5 · 13 BMW 1 6.5 · 17 BMW 1 6.5 · 11 BMW 5 · 15 X1 · E60 CCC small · ID5 big · 12 BMW 5 / 11 X3 · 09 X5 / 11 BMW 5 high · 11 BMW 7 high · **NBT 6.5** · NBT high (8.8 & 10.25) |
| 102 | CD Player Type | `CDPlayerType` | **Alpine** · Harman |
| 103 | AUX Switching Mode | `AUXSwitchingmode` | automatic · **Manual** |
| 156 | Parking View Button | `ParkingViewBtn` | **Disable** · Enable |
| 161 | Driver Position | `DriverPosition` | **LEFT** · RIGHT |
| 162 | Passenger Door Count | `PassengerDoorCount` | **4 doors** · 2 doors · Disable |
| 163 | E60 I-DRIVER | `E60Idriver` | **A** · B |
| 164 | System Power Off Time | `SystemPowerTime` | **Immediately after ACC off** · after 5 minutes |
| 165 | Measurement Unit | `MeasurmentUnit` | Km/h, °C · **MPH, °F** |
| 195 | Four Passenger Doors | `FourPassengerDoors` | close · **open** |
| 197 | CP/AA voice-grade channel | `CP/AA` | **Car** · Phone |
| 198 | Wheel scroll switch | iDrive rotary scroll | **close** · open |
| 201 | Door adjust | `door adjust` | **LEFT** · RIGHT |
| 202 | Turn and cut astern | turn signal → rear camera | **close** · open |
| 203 | Radar Cut Astern | radar → rear camera | **close** · open |
| 204 | Exit astern delay | `ExitAsternDelay` | **0 s** · 5 · 10 · 15 · 20 s |
| 205 | Climate Control Display | `ClimateControlDisplay` | **Enable** · Disable |
| 2   | Version | — | BM20250102 |

**Dropped from this build** (present in the 2024-11 `BM113.zip` config): the
whole `<arm_items>` block — **UIStyle** (BMW NBT / Audi A4L / BMW EVO / Audi Q5 /
BMW EVO new), **DefaultCarLog**, **FactoryPassword** = 1314, **Bluetooth**
(Android / BMW), **CarSeries** (1 / 2 / 3 / 5 / X1…X6), **ReverseSetting**
(aftermarket / OEM / decoder box / 360). Plus mcu_items **152** Nav Sound Mix,
**158** OEM Display Area (Full / Half), **166** GPU Debug Mode, **200** UI Select.
UIStyle survives as the `ui_select` key; the rest are gone.

---

## 4. Config keys

`/data/zkapp.cfg` is a flat `key value` store. `6789` wipes it. The MCU group is
mirrored to the co-processor whenever a Factory item changes, followed by
`import_param`.

**MCU / car** (mirrored to co-processor)
`car_param` `car_protocol` `car_touch_type` `ui_select` `drive_pos`
`door_display` `door_adjust_select` `air_display` `air_temp_select`
`unit_select` `link_sound_type` `music_change` `music_reversal_select`
`left_right_back_switch` `radar_back_switch` `back_exit_time` `reverse_detect`
`channel_select` `mirror_select` `import_param`

**Display**
`brightness` `daytime_light_num` `night_light_num` `is_auto_bright_switch`
`set_light` `luminance_num` `contrast_num` `contrast` `saturation_num`
`saturation` `hue_num` `screen_bg`

**Audio**
`car_volume` `telephone_volume` `telephone_volume_data` `navigation_volume`
`reverse_volume` `call_vol_key` `system_vol_key` `record_vol_key` `bass_volume`
`alto_volume` `high_volume` `bass_volume_data` `eq_style` `eq_menu`
`audio_play_mode` `music_play_mode_key`

**Reverse / parking**
`radar_display_switch` `track_display_switch` `back_display_switch`
`radar_back_switch` `back_exit_time` `reverse_detect`

**System / connectivity**
`language_select` `set_language` `hour_mode` `is_time_switch` `set_date` `stamp`
`unit_select` `wifi_password` `bt_power_key` `bt_load_num` `bt_transmit_num`
`is_bt_transmit_auto_connect_switch` `auto_link_full_screen` `link_mode`
`china_link_connect_type` `usb_mode` `k_mode_e` `lay_mode_e` `nkvioce_mode_e`

**`/res/etc/EasyUI.cfg`** (JSON, framework level — needs a full image repack)
`baud` 115200 · `uart` ttyS1 · `defBrightness` -1 · `screensaverTimeOut` -1 ·
`rotateScreen` 0 · `rotateTouch` 0 · `touchDev` /dev/input/event1 ·
`languageCode` zh_CN · `startupLibPath` /res/lib/libzkgui.so ·
`startupTouchCalib` false · `zkdebug` false
