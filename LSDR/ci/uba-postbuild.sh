#!/usr/bin/env bash
# UBA may resolve ci/... from the configured Unity project subfolder.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
exec bash "ci/uba-postbuild.sh" "$@"
