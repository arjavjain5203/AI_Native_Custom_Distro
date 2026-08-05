#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

printf '[build_iso] Synchronizing runtime and building AI OS ISO...\n'
"${REPO_ROOT}/scripts/build_and_test_iso.sh" "$@"

printf '[build_iso] Completed successfully. Generated ISO files are in %s/out.\n' "${REPO_ROOT}"
