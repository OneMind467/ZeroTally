#!/usr/bin/env bash
set -euo pipefail

# Audit a compiled APK manifest using aapt2 to confirm:
# 1. Zero permissions (no uses-permission / uses-permission-sdk-23 injected).
# 2. targetSdkVersion is 36 (Android 16).
# 3. android:allowBackup is false, android:fullBackupContent is false, and
#    android:dataExtractionRules is set (blocks Android 12/13+ D2D transfers).
# 4. android:debuggable is NOT true.
# 5. android:usesCleartextTraffic is explicitly false.
# 6. At most one component has android:exported="true" (main launcher activity).

if [[ $# -ne 1 ]]; then
  echo "Usage: $0 <path-to-apk>" >&2
  exit 2
fi

APK_PATH="$1"
if [[ ! -f "${APK_PATH}" ]]; then
  echo "ERROR: APK not found: ${APK_PATH}" >&2
  exit 2
fi

find_aapt2() {
  if command -v aapt2 >/dev/null 2>&1; then
    command -v aapt2
    return 0
  fi
  local sdk_root="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-$HOME/.buildozer/android/platform/android-sdk}}"
  if [[ -d "${sdk_root}/build-tools" ]]; then
    local candidate
    candidate="$(find "${sdk_root}/build-tools" -maxdepth 2 -type f -name aapt2 | sort -V | tail -n 1 || true)"
    if [[ -n "${candidate}" ]]; then
      echo "${candidate}"
      return 0
    fi
  fi
  return 1
}

AAPT2="$(find_aapt2 || true)"
if [[ -z "${AAPT2}" ]]; then
  echo "ERROR: aapt2 not found in PATH or ANDROID_SDK_ROOT/ANDROID_HOME build-tools." >&2
  exit 2
fi

echo "Using aapt2: ${AAPT2}"
echo "Auditing APK: ${APK_PATH}"

FAILED=0

echo "--- [1/6] Checking declared permissions ---"
PERMS_OUTPUT="$("${AAPT2}" dump permissions "${APK_PATH}")"
echo "${PERMS_OUTPUT}"
if echo "${PERMS_OUTPUT}" | grep -Eq 'uses-permission(-sdk-23)?'; then
  echo "FAIL: Unexpected permission(s) detected in manifest." >&2
  FAILED=1
else
  echo "PASS: Zero permissions declared."
fi

echo "--- [2/6] Checking targetSdkVersion ---"
BADGING_OUTPUT="$("${AAPT2}" dump badging "${APK_PATH}")"
if echo "${BADGING_OUTPUT}" | grep -q "targetSdkVersion:'36'"; then
  echo "PASS: targetSdkVersion is 36."
else
  echo "FAIL: targetSdkVersion is not 36." >&2
  echo "${BADGING_OUTPUT}" | grep -E "targetSdkVersion|sdkVersion" || true
  FAILED=1
fi

XMLTREE_OUTPUT="$("${AAPT2}" dump xmltree "${APK_PATH}" --file AndroidManifest.xml)"

echo "--- [3/6] Checking backup and data extraction rules ---"
ALLOW_BACKUP_LINE="$(echo "${XMLTREE_OUTPUT}" | grep -i "android:allowBackup" || true)"
FULL_BACKUP_LINE="$(echo "${XMLTREE_OUTPUT}" | grep -i "android:fullBackupContent" || true)"
DATA_EXTRACT_LINE="$(echo "${XMLTREE_OUTPUT}" | grep -i "android:dataExtractionRules" || true)"
echo "${ALLOW_BACKUP_LINE:-<allowBackup not explicitly set>}"
echo "${FULL_BACKUP_LINE:-<fullBackupContent not explicitly set>}"
echo "${DATA_EXTRACT_LINE:-<dataExtractionRules not explicitly set>}"

if echo "${ALLOW_BACKUP_LINE}" | grep -Eq '=\(type 0x12\)0x0|false'; then
  echo "PASS: android:allowBackup is false."
else
  echo "FAIL: android:allowBackup is not explicitly false." >&2
  FAILED=1
fi

if echo "${FULL_BACKUP_LINE}" | grep -Eq '=\(type 0x12\)0x0|false'; then
  echo "PASS: android:fullBackupContent is false."
else
  echo "FAIL: android:fullBackupContent is not explicitly false." >&2
  FAILED=1
fi

if [[ -n "${DATA_EXTRACT_LINE}" ]]; then
  echo "PASS: android:dataExtractionRules is set."
else
  echo "FAIL: android:dataExtractionRules is missing (required for Android 12/13+ D2D transfer blocking)." >&2
  FAILED=1
fi

echo "--- [4/6] Checking android:debuggable ---"
DEBUGGABLE_LINE="$(echo "${XMLTREE_OUTPUT}" | grep -i "android:debuggable" || true)"
echo "${DEBUGGABLE_LINE:-<not explicitly set (defaults to false)>}"
if echo "${DEBUGGABLE_LINE}" | grep -Eiq '=\(type 0x12\)0x(ffffffff|1)|=true'; then
  echo "FAIL: android:debuggable is true in release APK." >&2
  FAILED=1
else
  echo "PASS: android:debuggable is not true."
fi

echo "--- [5/6] Checking android:usesCleartextTraffic ---"
CLEARTEXT_LINE="$(echo "${XMLTREE_OUTPUT}" | grep -i "android:usesCleartextTraffic" || true)"
echo "${CLEARTEXT_LINE:-<not explicitly set>}"
if echo "${CLEARTEXT_LINE}" | grep -Eiq '=\(type 0x12\)0x0|false'; then
  echo "PASS: android:usesCleartextTraffic is false."
else
  echo "FAIL: android:usesCleartextTraffic is not explicitly false." >&2
  FAILED=1
fi

echo "--- [6/6] Checking exported components ---"
EXPORTED_TRUE_COUNT="$(echo "${XMLTREE_OUTPUT}" | grep -Eic 'android:exported.*(\(type 0x12\)0x(ffffffff|1)|=true)' || true)"
echo "Exported=true component count: ${EXPORTED_TRUE_COUNT}"
if [[ "${EXPORTED_TRUE_COUNT}" -le 1 ]]; then
  echo "PASS: At most one exported component (launcher activity only)."
else
  echo "FAIL: Expected at most 1 exported component, found ${EXPORTED_TRUE_COUNT}." >&2
  echo "${XMLTREE_OUTPUT}" | grep -i "android:exported" || true
  FAILED=1
fi

if [[ "${FAILED}" -ne 0 ]]; then
  echo "AUDIT FAILED." >&2
  exit 1
fi

echo "AUDIT PASSED: Zero permissions, targetSdkVersion=36, backup/D2D blocked, non-debuggable, cleartext disabled, <=1 exported component."
