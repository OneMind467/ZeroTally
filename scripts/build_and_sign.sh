#!/usr/bin/env bash
set -euo pipefail

# Build, manifest-audit, align (zipalign), and sign (apksigner) the release APK.
# Stores the 4096-bit RSA release keystore strictly OUTSIDE the project directory.

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
KEYSTORE_PATH="${KEYSTORE_PATH:-${HOME}/.secure-keystores/zerotally-release.keystore}"
KEY_ALIAS="${KEY_ALIAS:-zerotally-release}"

resolve_abs() {
  python3 -c 'import os, sys; print(os.path.realpath(sys.argv[1]))' "$1"
}

PROJECT_REAL="$(resolve_abs "${PROJECT_ROOT}")"
KEYSTORE_REAL="$(resolve_abs "${KEYSTORE_PATH}")"

case "${KEYSTORE_REAL}" in
  "${PROJECT_REAL}"|"${PROJECT_REAL}"/*)
    echo "ERROR: Keystore path MUST be outside the project directory: ${KEYSTORE_REAL}" >&2
    exit 2
    ;;
esac

find_build_tool() {
  local tool="$1"
  if command -v "${tool}" >/dev/null 2>&1; then
    command -v "${tool}"
    return 0
  fi
  local sdk_root="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-$HOME/.buildozer/android/platform/android-sdk}}"
  if [[ -d "${sdk_root}/build-tools" ]]; then
    local candidate
    candidate="$(find "${sdk_root}/build-tools" -maxdepth 2 -type f -name "${tool}" | sort -V | tail -n 1 || true)"
    if [[ -n "${candidate}" ]]; then
      echo "${candidate}"
      return 0
    fi
  fi
  return 1
}

ZIPALIGN="$(find_build_tool zipalign || true)"
APKSIGNER="$(find_build_tool apksigner || true)"
if [[ -z "${ZIPALIGN}" || -z "${APKSIGNER}" ]]; then
  echo "ERROR: zipalign and/or apksigner not found. Install Android SDK Build-Tools." >&2
  exit 2
fi

if [[ ! -f "${KEYSTORE_PATH}" ]]; then
  echo "[1/5] Generating 4096-bit RSA signing keystore at ${KEYSTORE_PATH}..."
  mkdir -p "$(dirname "${KEYSTORE_PATH}")"
  chmod 700 "$(dirname "${KEYSTORE_PATH}")"
  keytool -genkeypair -v \
    -keystore "${KEYSTORE_PATH}" \
    -alias "${KEY_ALIAS}" \
    -keyalg RSA \
    -keysize 4096 \
    -validity 10000
  chmod 600 "${KEYSTORE_PATH}"
else
  echo "[1/5] Using existing keystore at ${KEYSTORE_PATH}."
fi

echo "[2/5] Building release artifact with Buildozer..."
cd "${PROJECT_ROOT}"
buildozer android release

UNSIGNED_APK="$(ls -t "${PROJECT_ROOT}"/bin/*-release-unsigned.apk 2>/dev/null | head -n 1 || true)"
if [[ -z "${UNSIGNED_APK}" ]]; then
  echo "ERROR: Unsigned release APK not found in ${PROJECT_ROOT}/bin/" >&2
  exit 1
fi

echo "[3/5] Auditing compiled manifest..."
"${PROJECT_ROOT}/scripts/audit_manifest.sh" "${UNSIGNED_APK}"

ALIGNED_APK="${UNSIGNED_APK%-unsigned.apk}-aligned.apk"
SIGNED_APK="${UNSIGNED_APK%-unsigned.apk}-signed.apk"

echo "[4/5] Aligning APK with zipalign..."
"${ZIPALIGN}" -f -v -p 4 "${UNSIGNED_APK}" "${ALIGNED_APK}"

echo "[5/5] Signing and verifying APK with apksigner (v2/v3 only; v1 disabled)..."
"${APKSIGNER}" sign \
  --ks "${KEYSTORE_PATH}" \
  --ks-key-alias "${KEY_ALIAS}" \
  --v1-signing-enabled false \
  --v2-signing-enabled true \
  --v3-signing-enabled true \
  --out "${SIGNED_APK}" \
  "${ALIGNED_APK}"

"${APKSIGNER}" verify --min-sdk-version 24 --verbose --print-certs "${SIGNED_APK}"
rm -f "${ALIGNED_APK}"

cat <<EOF

Signed release APK ready:
  ${SIGNED_APK}

Install on device:
  adb install -r "${SIGNED_APK}"

Hardware acceptance checklist:
  1. Counting accuracy: + and - step by 1 and never drop below 0.
  2. Display stay-on: Screen stays lit past the system sleep timeout while open.
  3. Power-button override: Power button turns the screen off immediately.
  4. Background release: Minimizing/switching apps restores normal screen timeout.
  5. FLAG_SECURE: Screenshots and screen recording are blocked; Recents thumbnail is blanked.
  6. Tapjacking protection: Floating/overlay windows cannot pass taps through to + or -.
  7. Stateless exit & privacy: Reopening resets to 0; OS App Info shows 0 B user data and zero permissions.
EOF
