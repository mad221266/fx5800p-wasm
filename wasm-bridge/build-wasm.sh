
#!/bin/sh
set -eu

HERE="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
ROOT="$HERE/../source/u8-emu-frontend"
OUT="$HERE/../"

command -v emcc >/dev/null 2>&1 || {
  echo "Fehler: emcc (Emscripten) wurde nicht gefunden." >&2
  echo "Installiere Emscripten und aktiviere dessen Umgebung; siehe https://emscripten.org/docs/getting_started/downloads.html" >&2
  exit 127
}

emcc "$ROOT"/u8_emu/src/core/*.c \
     "$ROOT"/peripheral.c \
     "$HERE"/fx5800p_bridge.c \
     -I"$ROOT" -O3 -std=c11 \
     -sWASM=1 \
     -sMODULARIZE=1 \
     -sEXPORT_ES6=1 \
     -sENVIRONMENT=web \
     -sALLOW_MEMORY_GROWTH=1 \
     -sINITIAL_MEMORY=33554432 \
     -sEXPORTED_FUNCTIONS='["_malloc","_free","_fx_init","_fx_step","_fx_key_matrix","_fx_reset","_fx_lcd_ptr","_fx_lcd_width","_fx_lcd_height","_fx_lcd_writes","_fx_sfr_writes","_fx_sfr_max_value","_fx_pc","_fx_next_instruction","_fx_csr","_fx_dsr","_fx_psw","_fx_read_sfr","_fx_reset_memory_value","_fx_flash_size","_fx_flash_ptr","_fx_lcd_byte","_fx_lcd_sfr_pixel","_fx_lcd_sfr_active_pixels","_fx_last_write_address","_fx_last_write_size","_fx_last_write_success","_fx_lcd_ram_byte","_fx_gp_register","_fx_ea","_fx_er2","_fx_memory_at_ea","_fx_last_read_address","_fx_last_read_size","_fx_last_read_success","_fx_trace_run","_fx_trace_count","_fx_trace_value","_fx_lcd_buffer_byte","_fx_lcd_buffer_nonzero_bytes","_fx_lcd_buffer_active_pixels"]' \
     -sEXPORTED_RUNTIME_METHODS='["ccall","cwrap","HEAPU8"]' \
     -o "$OUT/fx5800p.js"

echo "WASM-Dateien erstellt: $OUT/fx5800p.js und $OUT/fx5800p.wasm"
