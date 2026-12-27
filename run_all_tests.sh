#!/bin/sh
# Run the complete automated test suite in one command.
#
# This is a thin wrapper over "./lampenladen test", which builds the container
# images once and then runs every tests/test_*.py file (discovered at run time,
# so new scenarios and their tests are picked up automatically). It needs
# only Docker.
#
# Usage: ./run_all_tests.sh
set -eu
cd "$(dirname "$0")"
exec ./lampenladen test
