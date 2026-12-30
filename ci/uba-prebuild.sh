#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
echo "LSDR prebuild hook started"
export PYTHONUTF8=1
mkdir -p .uba
touch .uba/build-start
python=python3
if command -v cygpath >/dev/null; then python=python.exe; fi
command -v "$python" >/dev/null || { echo "Missing Python 3 on builder" >&2; exit 2; }
git lfs version
"$python" ci/prepare.py --stage
(cd LSDR && bash move-packages.bash)
"$python" ci/prepare.py --verify-installed
echo "LSDR prebuild complete: SDK and game dependencies verified"
