#!/usr/bin/env bash
set -euo pipefail

# Provision a clean Ubuntu/Debian WSL2 or Linux build environment for Buildozer 1.6.0.
# Installs only the native dependencies required to compile Kivy 2.3.2 for Android.

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV_DIR="${PROJECT_ROOT}/.venv-build"

echo "[1/4] Updating package index and installing minimal native build dependencies..."
sudo apt-get update
sudo apt-get install -y --no-install-recommends \
  openjdk-17-jdk \
  git \
  zip \
  unzip \
  autoconf \
  automake \
  libtool \
  libltdl-dev \
  gettext \
  autopoint \
  pkg-config \
  zlib1g-dev \
  libncurses-dev \
  cmake \
  libffi-dev \
  libssl-dev \
  build-essential \
  python3-venv \
  python3-pip \
  ca-certificates

echo "[2/4] Creating isolated build virtual environment at ${VENV_DIR}..."
python3 -m venv "${VENV_DIR}"

echo "[3/4] Installing pinned framework and packaging dependencies..."
"${VENV_DIR}/bin/python" -m pip install --upgrade pip
"${VENV_DIR}/bin/python" -m pip install -r "${PROJECT_ROOT}/requirements.txt" -r "${PROJECT_ROOT}/requirements-build.txt"

echo "[4/4] Verifying pinned versions..."
"${VENV_DIR}/bin/python" -c "import kivy; print('Kivy:', kivy.__version__)"
"${VENV_DIR}/bin/buildozer" --version

echo "Done. Activate with: source \"${VENV_DIR}/bin/activate\""
