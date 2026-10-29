#!/bin/zsh
set -eu
NSGS_PROJECT_DIR=${0:A:h}
exec /usr/bin/python3 "$NSGS_PROJECT_DIR/scripts/p1.py" --candidate sikarugir10-dxmt steam
