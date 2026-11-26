#!/bin/sh
set -eu
HERE="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
ROOT="$HERE/../source/u8-emu-frontend"
OUT="$HERE/libfx5800p_test.so"
cc -std=c11 -O2 -fPIC -shared -I"$ROOT" \
  "$ROOT"/u8_emu/src/core/*.c "$ROOT"/peripheral.c \
  "$HERE"/fx5800p_bridge.c -o "$OUT"
echo "Native smoke-test library built: $OUT"
echo "Note: Linux .so is only a build check, not an iPhone binary."
