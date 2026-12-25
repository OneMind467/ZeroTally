[app]

# (str) Title of your application
title = ZeroTally

# (str) Package name
package.name = zerotally

# (str) Package domain (needed for android/ios packaging)
package.domain = org.offline.tally

# (str) Source code where the main.py live
source.dir = .

# (list) Source files to include (only Python source required)
source.include_exts = py

# (list) List of directory to exclude (let empty to not exclude anything)
source.exclude_dirs = tests, bin, .git, .github, .venv, venv, .venv-build, __pycache__, .pytest_cache, scripts, docs, .buildozer, android_res, assets, .vscode, p4a_recipes

# (list) List of exclusions using pattern matching
source.exclude_patterns = *.pyc, *.pyo, *.spec, *.md, *.sh, *.ps1, *.keystore, *.jks, requirements*.txt, pytest.ini, pyproject.toml

# (str) Application versioning
version = 1.0.0

# (list) Application requirements (exact pinned version)
requirements = python3,kivy==2.3.2,pyjnius

# (str) Icon of the application (legacy Android < 8.0)
icon.filename = %(source.dir)s/assets/icon.png

# (str) Adaptive icon layers (Android 8.0+ / API 26+)
icon.adaptive_foreground.filename = %(source.dir)s/assets/icon_fg.png
icon.adaptive_background.filename = %(source.dir)s/assets/icon_bg.png

# (str) Supported orientation (one of landscape, sensorLandscape, portrait, all)
orientation = all

# (bool) Indicate if the application should be fullscreen or not
fullscreen = 0

#
# Android specific
#

# (list) Permissions - intentionally EMPTY (zero-permission sandbox)
android.permissions =

# (bool) Do NOT request WAKE_LOCK permission; FLAG_KEEP_SCREEN_ON is managed per-window
android.wakelock = False

# (bool) Disable Android Auto Backup and cloud data transfer
android.allow_backup = False

# (int) Target Android API (Android 16 / API 36)
android.api = 36

# (int) Minimum API your APK / AAB will support
android.minapi = 24

# (int) NDK API level for native compilation (match minapi)
android.ndk_api = 24

# (str) Android NDK version compatible with API 36
android.ndk = 28c

# (list) Additional Android resources (Android 12/13+ D2D & cloud backup exclusion rules)
android.add_resources = %(source.dir)s/android_res/xml/data_extraction_rules.xml:xml/data_extraction_rules.xml

# (str) Extra attributes injected into <application> (disable fullBackupContent, D2D transfer, cleartext)
android.extra_manifest_application_arguments = %(source.dir)s/android_res/extra_manifest_application_arguments.txt

# (list) The Android archs to build for (64-bit ARM for modern Android 13+ devices like Realme 9 SE)
android.archs = arm64-v8a

# (str) Local python-for-android recipe overrides (guards Kivy 2.3.2 against p4a master's 2.3.1-only patch)
p4a.local_recipes = %(source.dir)s/p4a_recipes

# (bool) Do not silently accept SDK licenses
android.accept_sdk_license = False

# (str) Release artifact format: use 'apk' for direct install or 'aab' for Google Play
android.release_artifact = apk

# (str) Debug artifact format
android.debug_artifact = apk

# (str) Silence app logcat output in production builds
android.logcat_filters = *:S

[buildozer]

# (int) Log level (0 = error only, 1 = info, 2 = debug)
log_level = 0

# (int) Display warning if buildozer is run as root
warn_on_root = 1
