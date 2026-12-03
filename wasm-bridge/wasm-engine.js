
export async function createFx5800P({
  romUrl = "./assets/romA27.bin",
  flashUrl = "./assets/gy344flash.bin"
} = {}) {
  const { default: createModule } = await import("../fx5800p.js");
  const Module = await createModule();

  const [romResponse, flashResponse] = await Promise.all([
    fetch(romUrl),
    fetch(flashUrl)
  ]);

  if (!romResponse.ok || !flashResponse.ok) {
    throw new Error("ROM-/Flash-Datei konnte nicht geladen werden.");
  }

  const rom = new Uint8Array(await romResponse.arrayBuffer());
  const flash = new Uint8Array(await flashResponse.arrayBuffer());

  const romPtr = Module._malloc(rom.length);
  const flashPtr = Module._malloc(flash.length);

  if (!romPtr || !flashPtr) {
    throw new Error("Nicht genügend Speicher für ROM/Flash.");
  }

  Module.HEAPU8.set(rom, romPtr);
  Module.HEAPU8.set(flash, flashPtr);

  const result = Module._fx_init(
    romPtr,
    rom.length,
    flashPtr,
    flash.length
  );

  Module._free(romPtr);
  Module._free(flashPtr);

  if (result !== 0) {
    throw new Error(
      `FX-5800P-Initialisierung fehlgeschlagen (${result}).`
    );
  }

  function combineRegisterBytes(registers, index) {
    return (
      (registers[index] & 0xff) |
      ((registers[(index + 1) & 15] & 0xff) << 8)
    );
  }

  function getLCDBufferDiagnostics() {
    return {
      bytes: Array.from(
        { length: 384 },
        (_, i) => Module._fx_lcd_buffer_byte(i)
      ),
      nonzeroBytes: Module._fx_lcd_buffer_nonzero_bytes(),
      activePixels: Module._fx_lcd_buffer_active_pixels()
    };
  }

  function readLCD() {
    const bytes = getLCDBufferDiagnostics().bytes;
    const pixels = new Uint8Array(96 * 32);

    for (let row = 0; row < 32; row++) {
      for (let byteColumn = 0; byteColumn < 12; byteColumn++) {
        const value = bytes[row * 12 + byteColumn];

        for (let bit = 0; bit < 8; bit++) {
          const pixelIndex = row * 96 + byteColumn * 8 + bit;
          const mask = 1 << (7 - bit);

          pixels[pixelIndex] = (value & mask) ? 3 : 0;
        }
      }
    }

    return pixels;
  }

  return {
    module: Module,

    step(cycles = 12000) {
      Module._fx_step(cycles);
    },

    pressMatrix(ki, ko) {
      Module._fx_key_matrix(ki, ko, 1);
    },

    releaseMatrix(ki, ko) {
      Module._fx_key_matrix(ki, ko, 0);
    },

    reset() {
      Module._fx_reset();
    },

    runTrace(count = 1000) {
      const actualCount = Math.max(
        0,
        Math.min(5000, Math.floor(count))
      );

      const total = Module._fx_trace_run(actualCount);
      const entries = [];

      for (let i = 0; i < total; i++) {
        const value = (field) =>
          Module._fx_trace_value(i, field);

        const registers = Array.from(
          { length: 16 },
          (_, reg) => value(15 + reg)
        );

        const writeValueLow = value(31);
        const writeValueHigh = value(32);

        entries.push({
          pcBefore: value(0),
          instruction: value(1),
          csrBefore: value(2),

          pcAfter: value(3),
          csrAfter: value(4),
          psw: value(5),
          dsr: value(6),
          ea: value(7),
          er2: value(8),

          readAddress: value(9),
          readSize: value(10),
          readSuccess: value(11),

          writeAddress: value(12),
          writeSize: value(13),
          writeSuccess: value(14),

          writeValueLow,
          writeValueHigh,

          registers,

          r6: registers[6],
          er4: combineRegisterBytes(registers, 4),
          fp: combineRegisterBytes(registers, 14)
        });
      }

      return entries;
    },

    readLCD,

    getLCDBufferDiagnostics,

    getRegisters() {
      const gpRegisters = Array.from(
        { length: 16 },
        (_, i) => Module._fx_gp_register(i)
      );

      const lcdBuffer = getLCDBufferDiagnostics();

      return {
        pc: Module._fx_pc(),
        nextInstruction: Module._fx_next_instruction(),
        csr: Module._fx_csr(),
        dsr: Module._fx_dsr(),
        psw: Module._fx_psw(),

        gpRegisters,

        r6: gpRegisters[6],
        er4: combineRegisterBytes(gpRegisters, 4),
        fp: combineRegisterBytes(gpRegisters, 14),

        ea: Module._fx_ea(),
        er2: Module._fx_er2(),
        memoryAtEa: Module._fx_memory_at_ea(),

        lastReadAddress: Module._fx_last_read_address(),
        lastReadSize: Module._fx_last_read_size(),
        lastReadSuccess: Module._fx_last_read_success(),

        sfr30: Module._fx_read_sfr(0x30),
        sfr31: Module._fx_read_sfr(0x31),
        sfr32: Module._fx_read_sfr(0x32),
        sfr33: Module._fx_read_sfr(0x33),

        resetMemoryValue: Module._fx_reset_memory_value(),

        lcdWrites: Module._fx_lcd_writes(),
        sfrWrites: Module._fx_sfr_writes(),
        sfrMaxValue: Module._fx_sfr_max_value(),
        sfrActivePixels: Module._fx_lcd_sfr_active_pixels(),

        lcdBufferBytes: lcdBuffer.bytes,
        lcdBufferNonzeroBytes: lcdBuffer.nonzeroBytes,
        lcdBufferActivePixels: lcdBuffer.activePixels,

        lastWriteAddress: Module._fx_last_write_address(),
        lastWriteSize: Module._fx_last_write_size(),
        lastWriteSuccess: Module._fx_last_write_success(),

        lcdRamBytes: Array.from(
          { length: 384 },
          (_, i) => Module._fx_lcd_ram_byte(i)
        ),

        lcdBytes: Array.from(
          { length: 384 },
          (_, i) => Module._fx_lcd_byte(i)
        ),

        lcdSfrPixels: Array.from(
          { length: 3072 },
          (_, i) => Module._fx_lcd_sfr_pixel(i)
        )
      };
    },

    saveFlash() {
      const ptr = Module._fx_flash_ptr();
      const size = Module._fx_flash_size();

      return Module.HEAPU8.slice(ptr, ptr + size);
    },

    dimensions: { width: 96, height: 32 }
  };
}
