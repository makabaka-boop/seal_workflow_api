#!/bin/bash
# Unified entry point for the seal_workflow_api unit test suite.
#
# Usage:
#   ./run_tests.sh             # run the entire test suite
#   ./run_tests.sh tests/test_models.py
#   ./run_tests.sh -k submit   # forward args to pytest
#   COVERAGE=1 ./run_tests.sh  # run with coverage report
#
# The script makes sure pytest is invoked with the repository root as the
# working directory, regardless of where the user calls it from.

set -eo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

PYTHON_BIN="${PYTHON:-python}"

PYTEST_ARGS=("$@")

if [[ "${COVERAGE:-0}" == "1" ]]; then
    if ! "$PYTHON_BIN" -c "import pytest_cov" >/dev/null 2>&1; then
        echo "[run_tests.sh] pytest-cov not installed; falling back to plain pytest" >&2
    else
        PYTEST_ARGS+=("--cov=." "--cov-report=term-missing")
    fi
fi

exec "$PYTHON_BIN" -m pytest "${PYTEST_ARGS[@]}"
