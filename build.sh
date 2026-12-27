#!/bin/bash
# Builds the test (needs Docker). Everything is logged to build.log.
set -eo pipefail
cd "$(dirname "$0")"
{
  docker build -t openpod-switch2 .
  docker run --rm -v "$PWD:/kit" -w /kit openpod-switch2 bash /kit/compile.sh
} 2>&1 | tee build.log
