#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
echo "LSDR postbuild hook started"
export PYTHONUTF8=1
: "${UNITY_PLAYER_PATH:?Missing UNITY_PLAYER_PATH from UBA}"
python=python3
if command -v cygpath >/dev/null; then
    python=python.exe
    for key in UNITY_PLAYER_PATH OUTPUT_DIRECTORY UNITY_BUILD_OUTPUT_PATH BUILD_OUTPUT_DIRECTORY ANDROID_HOME ANDROID_SDK_ROOT; do
        if [[ -n "${!key:-}" ]]; then
            export "$key=$(cygpath -wa "${!key}")"
        fi
    done
fi
command -v "$python" >/dev/null || { echo "Missing Python 3 on builder" >&2; exit 2; }
"$python" ci/inspect_apk.py
