#!/bin/bash
set -euo pipefail
NSGS_MODE="${1:-run}"
NSGS_ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$NSGS_ROOT_DIR"
case "$NSGS_MODE" in
  run|--build-only|--verify|--debug|--logs|--telemetry) ;;
  *) echo "Usage: $0 [--build-only|--verify|--debug|--logs|--telemetry]" >&2; exit 2 ;;
esac
# Only this generated launcher is stopped. Wine/game sessions are independent.
/usr/bin/python3 scripts/build_bundle.py stop-launcher
/usr/bin/swift build --jobs 2
/usr/bin/python3 scripts/build_bundle.py bundle
NSGS_APP="$NSGS_ROOT_DIR/dist/NSGS.app"
case "$NSGS_MODE" in
  --build-only) ;;
  --debug) /usr/bin/lldb -- "$NSGS_APP/Contents/MacOS/NSGS" ;;
  *)
    /usr/bin/open -n "$NSGS_APP"
    case "$NSGS_MODE" in
      --verify) /usr/bin/python3 scripts/build_bundle.py verify-launcher ;;
      --logs) /usr/bin/log stream --info --style compact --predicate 'process == "NSGS"' ;;
      --telemetry) /usr/bin/log stream --info --style compact --predicate 'subsystem == "io.github.Hv-vH.NSGS"' ;;
    esac
    ;;
esac
