# ZeroTally — Secure Offline Tally Counter

Single-screen, zero-permission, volatile RAM-only tally counter built with **Kivy 2.3.2** and configured for **Buildozer 1.6.0** targeting **Android 16 (API 36)** with full compatibility down to **Android 7.0 (API 24)** (including **Android 13 / realme UI 4.0**).

## Security Architecture

- **Volatile RAM only**: No database, no local files, no analytics, and no logging (`KIVY_NO_CONFIG=1`, `KIVY_NO_FILELOG=1`, `KIVY_NO_CONSOLELOG=1`, `KIVY_NO_ENV_CONFIG=1`, and `KIVY_NO_ARGS=1` set prior to importing Kivy). `TallyCounterApp.user_data_dir` and `get_application_config()` return `""` and `open_settings()` returns `False`.
- **Android window security** ([`tally_app/screen.py`](tally_app/screen.py)):
  - **Recents & capture protection (`FLAG_SECURE`)**: Permanently set on the Android Activity window so Android 13 / realme UI 4.0 blocks screenshots, screen recording, unsecure cast displays, and writing Recents thumbnail snapshots to disk. Never cleared on `on_pause()` or `on_stop()`.
  - **Tapjacking / overlay defense (`setFilterTouchesWhenObscured(True)`)**: Applied on the window's decor view on the UI thread to reject touches while another app draws an overlay over `+` or `-` — requires **zero permissions** (avoids `HIDE_OVERLAY_WINDOWS`).
  - **Permissionless keep-screen-on (`FLAG_KEEP_SCREEN_ON`)**: Added on `on_start`/`on_resume` and cleared on `on_pause`/`on_stop`. Never requests `WAKE_LOCK`.
  - **iOS**: Toggles `UIApplication.sharedApplication().idleTimerDisabled` via `pyobjus`.
- **Hardened counter engine** ([`tally_app/counter.py`](tally_app/counter.py)): Hard floor at `0`, bounded upper cap (`999_999_999`, absolute ceiling `2_147_483_647`), `threading.Lock` on all reads/writes, fixed `__slots__`, external attribute mutation/deletion blocked, and pickling/serialization disabled.
- **Minimal UI** ([`tally_app/ui.py`](tally_app/ui.py)): Single screen with only the count display, `+`, and `-` buttons, with vertical cutout/gesture-bar padding for 20:9 displays. `-` is disabled at `0`; `+` is disabled at the upper cap.
- **Zero-permission manifest & Android 12/13+ transfer lockdown**:
  - [`buildozer.spec`](buildozer.spec): `android.permissions =`, `android.wakelock = False`, `android.allow_backup = False`, `android.api = 36`, `android.minapi = 24`, `android.ndk_api = 24`, `requirements = python3,kivy==2.3.2,pyjnius`, `log_level = 0`, `android.logcat_filters = *:S`.
  - [`android_res/xml/data_extraction_rules.xml`](android_res/xml/data_extraction_rules.xml): Explicitly excludes `root`, `file`, `database`, `sharedpref`, and `external` for both `<cloud-backup>` and `<device-transfer>` (closing the Android 12/13+ device-to-device migration gap).
  - [`android_res/extra_manifest_application_arguments.txt`](android_res/extra_manifest_application_arguments.txt): Sets `android:fullBackupContent="false"`, `android:dataExtractionRules="@xml/data_extraction_rules"`, and `android:usesCleartextTraffic="false"`.
- **Hardened release signing & 6-point manifest audit**:
  - [`scripts/build_and_sign.sh`](scripts/build_and_sign.sh): Signs with an offline 4096-bit RSA keystore outside the repository using **APK Signature Scheme v2 & v3 only** (`--v1-signing-enabled false`, mitigating Janus CVE-2017-13156).
  - [`scripts/audit_manifest.sh`](scripts/audit_manifest.sh): Verifies via `aapt2`: (1) zero permissions, (2) `targetSdkVersion=36`, (3) `allowBackup=false` + `fullBackupContent=false` + `dataExtractionRules` set, (4) not `debuggable`, (5) `usesCleartextTraffic=false`, (6) at most 1 exported component.

## Android Icons

- Legacy icon (`512×512` PNG): [`assets/icon.png`](assets/icon.png)
- Adaptive foreground (`512×512` transparent PNG, safe-zone centered): [`assets/icon_fg.png`](assets/icon_fg.png)
- Adaptive background (`512×512` solid `#0F172A` PNG): [`assets/icon_bg.png`](assets/icon_bg.png)

## Desktop Verification (Windows PowerShell)

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

Run the desktop app locally:

```powershell
.\.venv\Scripts\python.exe main.py
```

## Build & Install on Realme 9 Speed Edition (Android 13 / realme UI 4.0)

### Option 0 — GitHub Actions Cloud Build (No WSL2 Needed)

Every push to `main` (or manual run from the **Actions** tab) triggers [`.github/workflows/build-android.yml`](.github/workflows/build-android.yml), which:

1. Runs the full `pytest` security & UI suite headless.
2. Builds the release APK with **Buildozer 1.6.0** on `ubuntu-24.04`.
3. Runs the 6-point `aapt2` manifest audit (`scripts/audit_manifest.sh`).
4. Aligns with `zipalign`, signs with **APK Signature Scheme v2 & v3 only** (`--v1-signing-enabled false`), verifies with `apksigner`, and computes `SHA256SUMS.txt`.
5. Uploads the `ZeroTally-Android-APK` artifact (containing `ZeroTally-release-signed.apk`, `ZeroTally-release-unsigned.apk`, and `SHA256SUMS.txt`) for 14 days.

To download: open your GitHub repo → **Actions** tab → latest green run → scroll to **Artifacts** → download **ZeroTally-Android-APK** and unzip it.

> **Signing key note**: Without repository secrets, CI generates a fresh ephemeral 4096-bit RSA key per run (immediately installable; future updates require uninstalling the older copy first). For seamless in-place updates, add these 4 repository secrets under **Settings → Secrets and variables → Actions**: `KEYSTORE_BASE64`, `KEYSTORE_PASS`, `KEY_ALIAS`, and `KEY_PASS`.

> For local offline builds, you can also use Windows **WSL2 (Ubuntu)** below.

### 1. Local Offline Build, Audit & Sign (WSL2 Ubuntu on Windows)

1. Install WSL2 (one-time, in **Administrator PowerShell**, then reboot):
   ```powershell
   wsl --install -d Ubuntu
   ```
2. Inside the **Ubuntu (WSL2)** terminal, copy the project to your Linux filesystem for fast builds and run the build pipeline:
   ```bash
   cp -r /mnt/d/secure-tally-counter ~/zerotally
   cd ~/zerotally
   chmod +x scripts/*.sh
   ./scripts/setup_wsl2.sh
   source .venv-build/bin/activate
   ./scripts/build_and_sign.sh
   ```
3. Copy the signed APK back to Windows:
   ```bash
   cp bin/*-release-signed.apk /mnt/d/secure-tally-counter/zerotally-release-signed.apk
   ```

### 2. Install on Realme 9 Speed Edition (realme UI 4.0 / Android 13)

- **Option A — Direct USB file transfer (no ADB needed)**:
  1. Connect your Realme 9 SE to your PC via USB and choose **File transfer / Android Auto**.
  2. Copy `zerotally-release-signed.apk` to the phone's `Download` folder.
  3. On the phone, open **My Files** → **Downloads** → tap `zerotally-release-signed.apk`.
  4. When prompted, allow **Install unknown apps** for My Files (**Settings → Apps → Special app access → Install unknown apps → My Files → Allow**).
  5. Tap **Install**. (For extra security, revoke **Install unknown apps** for My Files immediately after installation.)

- **Option B — ADB over USB**:
  1. Enable Developer Options: **Settings → About device → Version → Version number** (tap 7 times).
  2. Enable USB Debugging: **Settings → Additional settings → Developer options → USB debugging → ON**.
  3. On Windows (with Android Platform-Tools installed):
     ```powershell
     adb devices
     adb install -r D:\secure-tally-counter\zerotally-release-signed.apk
     ```
  4. Turn **USB debugging** back **OFF** when finished.

### 3. Hardware & Security Verification Checklist (realme UI 4.0)

1. **Zero permissions & zero storage**: Open **Settings → Apps → App management → ZeroTally**:
   - **Permissions** → *No permissions allowed / requested*.
   - **Storage usage → Data** → *0 B* (or negligible OS cache only).
2. **Counting accuracy**: `+` and `-` step by 1; `-` stays disabled at `0`.
3. **Display stay-on**: Screen stays lit past the phone's **Auto screen off** timeout while ZeroTally is open.
4. **Power-button override**: Side power button turns the screen off immediately.
5. **Background release**: Home/Recents restores normal screen sleep timeout.
6. **`FLAG_SECURE` check**: Taking a screenshot shows a blocked warning; opening **Recents** shows a blank/blacked-out preview.
7. **Tapjacking check**: Opening a floating window/bubble over `+` or `-` prevents touch pass-through to obscured buttons.
8. **Stateless exit**: Swipe ZeroTally closed from Recents and reopen → count resets to `0`.
