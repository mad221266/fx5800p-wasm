
#include <stdint.h>
#include <stdbool.h>
#include <stdlib.h>
#include <string.h>

#include "u8_emu/src/core/core.h"
#include "u8_emu/src/core/mem.h"
#include "u8_emu/src/core/regs.h"

#define FX_TRACE_MAX 5000
#define FX_TRACE_FIELDS 33

struct fx_trace_entry {
    uint32_t value[FX_TRACE_FIELDS];
};

struct config {
    int hwid;
    bool real_hw, ko_mode, sample, is_5800p;
    uint8_t pd_value;
    uint8_t *rom, *flash, *ram, *sfr, *emu_seg;
    uint8_t (*sfr_write[0x1000])(uint16_t, uint8_t);
    int flash_mode;
};

extern void setup_mcu(
    struct config *,
    struct u8_core *,
    uint8_t *,
    uint8_t *,
    int,
    int
);

extern void core_step(struct config *, struct u8_core *);

static struct config cfg;
static struct u8_core core;
static uint8_t *rom_buf, *flash_buf;

static uint8_t lcd[32][96];
static uint8_t lcd_sfr[32][96];

static uint32_t lcd_write_count;
static uint32_t sfr_write_count;
static uint32_t sfr_max_value;

static bool pressed[8][8];

static struct fx_trace_entry trace_buffer[FX_TRACE_MAX];
static uint32_t trace_count;

static void clear_lcd_diagnostics(void) {
    memset(lcd, 0, sizeof(lcd));
    memset(lcd_sfr, 0, sizeof(lcd_sfr));

    lcd_write_count = 0;
    sfr_write_count = 0;
    sfr_max_value = 0;
}

static void refresh_lcd_from_ram(void) {
    for (unsigned y = 0; y < 32; ++y) {
        for (unsigned byte_x = 0; byte_x < 12; ++byte_x) {
            uint8_t value =
                cfg.sfr[0x800u + y * 0x10u + byte_x];

            for (unsigned b = 0; b < 8; ++b) {
                uint8_t pixel =
                    (value & (1u << (7u - b))) ? 3 : 0;

                lcd[y][byte_x * 8u + b] = pixel;
                lcd_sfr[y][byte_x * 8u + b] = pixel;
            }
        }
    }
}

static uint8_t write_dsr(uint16_t addr, uint8_t value) {
    (void)addr;
    core.regs.dsr = value;
    return value;
}

static uint8_t sfr_store(uint16_t addr, uint8_t value) {
    (void)addr;
    return value;
}

static uint8_t keep_four(uint16_t addr, uint8_t value) {
    (void)addr;
    (void)value;
    return 4;
}

static uint8_t mask_3_bits(uint16_t addr, uint8_t value) {
    (void)addr;
    return value & 0x07;
}

static uint8_t mask_5_bits(uint16_t addr, uint8_t value) {
    (void)addr;
    return value & 0x1f;
}

static uint8_t screen_write(uint16_t addr, uint8_t value) {
    unsigned rel = (unsigned)addr - 0x800u;
    unsigned y = rel / 0x10u;
    unsigned byte_x = rel % 0x10u;

    if (y < 32 && byte_x < 12) {
        sfr_write_count++;

        if (value > sfr_max_value) {
            sfr_max_value = value;
        }

        lcd_write_count++;

        unsigned x = byte_x * 8u;

        for (unsigned b = 0; b < 8; ++b) {
            uint8_t pixel =
                (value & (1u << (7u - b))) ? 3 : 0;

            lcd_sfr[y][x + b] = pixel;
        }
    }

    return value;
}

static void update_keyboard(void) {
    uint8_t ko = cfg.sfr[0x46];
    uint8_t ki = 0xff;

    for (unsigned row = 0; row < 8; ++row) {
        for (unsigned col = 0; col < 8; ++col) {
            if (pressed[row][col] && (ko & (1u << col))) {
                ki &= (uint8_t)~(1u << row);
            }
        }
    }

    cfg.sfr[0x40] = ki;
}

static void reset_fx_core(void) {
    u8_reset(&core);
    write_mem_data(&core, 4, 0x7ffe, 2, 0x44ff);

    memset(pressed, 0, sizeof(pressed));
    update_keyboard();

    clear_lcd_diagnostics();
    trace_count = 0;

    refresh_lcd_from_ram();
}

int fx_init(
    uint8_t *rom,
    uint32_t rom_len,
    uint8_t *flash,
    uint32_t flash_len
) {
    if (!rom || !rom_len || rom_len > 0x80000 ||
        !flash || !flash_len || flash_len > 0x80000) {
        return -1;
    }

    free(rom_buf);
    free(flash_buf);

    rom_buf = malloc(0x80000);
    flash_buf = malloc(0x80000);

    if (!rom_buf || !flash_buf) return -2;

    memset(rom_buf, 0x00, 0x80000);
    memcpy(rom_buf, rom, rom_len);

    memset(flash_buf, 0x00, 0x80000);
    memcpy(flash_buf, flash, flash_len);

    memset(&cfg, 0, sizeof(cfg));
    memset(&core, 0, sizeof(core));
    memset(pressed, 0, sizeof(pressed));

    clear_lcd_diagnostics();
    trace_count = 0;

    cfg.hwid = 2;
    cfg.real_hw = false;
    cfg.ko_mode = false;
    cfg.sample = false;
    cfg.is_5800p = true;
    cfg.pd_value = 0;

    setup_mcu(
        &cfg,
        &core,
        rom_buf,
        flash_buf,
        0x8000,
        0x7000
    );

    cfg.sfr[0x46] = 4;

    cfg.sfr_write[0] = write_dsr;
    cfg.sfr_write[0x40] = sfr_store;
    cfg.sfr_write[0x46] = keep_four;

    cfg.sfr_write[0x30] = mask_3_bits;
    cfg.sfr_write[0x31] = mask_3_bits;
    cfg.sfr_write[0x32] = mask_5_bits;
    cfg.sfr_write[0x33] = mask_3_bits;

    for (unsigned row = 0; row < 32; ++row) {
        for (unsigned col = 0; col < 12; ++col) {
            cfg.sfr_write[0x800 + row * 0x10 + col] =
                screen_write;
        }
    }

    reset_fx_core();

    return 0;
}

void fx_step(uint32_t count) {
    if (count > 2000000u) {
        count = 2000000u;
    }

    for (uint32_t i = 0; i < count; ++i) {
        core_step(&cfg, &core);
        update_keyboard();
        refresh_lcd_from_ram();
    }
}

/* Automatische CPU-Schritt-Aufzeichnung. */
uint32_t fx_trace_run(uint32_t count) {
    if (count > FX_TRACE_MAX) {
        count = FX_TRACE_MAX;
    }

    trace_count = 0;

    for (uint32_t i = 0; i < count; ++i) {
        struct fx_trace_entry *entry = &trace_buffer[trace_count];

        memset(entry, 0, sizeof(*entry));

        entry->value[0] = core.regs.pc;
        entry->value[1] = read_mem_code(
            &core,
            core.regs.csr,
            core.regs.pc,
            2
        );
        entry->value[2] = core.regs.csr;

        core_step(&cfg, &core);
        update_keyboard();
        refresh_lcd_from_ram();

        entry->value[3] = core.regs.pc;
        entry->value[4] = core.regs.csr;
        entry->value[5] = core.regs.psw;
        entry->value[6] = core.regs.dsr;
        entry->value[7] = core.regs.ea;
        entry->value[8] = read_reg_er(&core, 2);

        entry->value[9] = core.last_read;
        entry->value[10] = core.last_read_size;
        entry->value[11] = core.last_read_success ? 1 : 0;

        entry->value[12] = core.last_write;
        entry->value[13] = core.last_write_size;
        entry->value[14] = core.last_write_success ? 1 : 0;

        /*
         * Den gerade beschriebenen Speicherinhalt zurücklesen.
         * Der Wert wird in zwei 32-Bit-Hälften gespeichert.
         */
        uint64_t write_value = 0;

        if (core.last_write_success &&
            core.last_write_size > 0 &&
            core.last_write_size <= 8) {
            uint8_t write_segment =
                (uint8_t)(core.last_write >> 16);

            uint16_t write_offset =
                (uint16_t)core.last_write;

            write_value = read_mem_data(
                &core,
                write_segment,
                write_offset,
                core.last_write_size
            );
        }

        entry->value[31] =
            (uint32_t)(write_value & 0xffffffffu);

        entry->value[32] =
            (uint32_t)(write_value >> 32);

        for (uint32_t reg = 0; reg < 16; ++reg) {
            entry->value[15 + reg] = core.regs.gp[reg];
        }

        trace_count++;
    }

    return trace_count;
}

uint32_t fx_trace_count(void) {
    return trace_count;
}

uint32_t fx_trace_value(uint32_t index, uint32_t field) {
    if (index >= trace_count || field >= FX_TRACE_FIELDS) {
        return 0;
    }

    return trace_buffer[index].value[field];
}

uint32_t fx_lcd_byte(uint32_t index) {
    if (index >= 384) return 0;

    unsigned row = index / 12;
    unsigned col = index % 12;

    uint32_t value = 0;

    for (unsigned b = 0; b < 8; ++b) {
        if (lcd[row][col * 8 + b]) {
            value |= 1u << (7u - b);
        }
    }

    return value;
}

uint32_t fx_lcd_sfr_pixel(uint32_t index) {
    if (index >= 32u * 96u) return 0;

    unsigned row = index / 96u;
    unsigned col = index % 96u;

    return lcd_sfr[row][col];
}

uint32_t fx_lcd_sfr_active_pixels(void) {
    uint32_t count = 0;

    for (unsigned y = 0; y < 32; ++y) {
        for (unsigned x = 0; x < 96; ++x) {
            if (lcd_sfr[y][x] != 0) {
                count++;
            }
        }
    }

    return count;
}

void fx_key_matrix(uint32_t ki, uint32_t ko, int down) {
    if (ki > 7 || ko > 7) return;

    pressed[ki][ko] = down ? true : false;
    update_keyboard();
}

void fx_reset(void) {
    if (rom_buf && flash_buf) {
        reset_fx_core();
    }
}

uint8_t *fx_lcd_ptr(void) {
    return &lcd[0][0];
}

uint32_t fx_lcd_width(void) {
    return 96;
}

uint32_t fx_lcd_height(void) {
    return 32;
}

uint32_t fx_lcd_writes(void) {
    return lcd_write_count;
}

uint32_t fx_sfr_writes(void) {
    return sfr_write_count;
}

uint32_t fx_sfr_max_value(void) {
    return sfr_max_value;
}

uint32_t fx_pc(void) {
    return core.regs.pc;
}

uint32_t fx_next_instruction(void) {
    return read_mem_code(
        &core,
        core.regs.csr,
        core.regs.pc,
        2
    );
}

uint32_t fx_csr(void) {
    return core.regs.csr;
}

uint32_t fx_dsr(void) {
    return core.regs.dsr;
}

uint32_t fx_read_sfr(uint32_t a) {
    return (a < 0x1000 && cfg.sfr) ? cfg.sfr[a] : 0;
}

uint32_t fx_reset_memory_value(void) {
    return (uint32_t)read_mem_data(&core, 4, 0x7ffe, 2);
}

uint32_t fx_flash_size(void) {
    return 0x80000;
}

uint32_t fx_psw(void) {
    return core.regs.psw;
}

uint8_t *fx_flash_ptr(void) {
    return flash_buf;
}

uint32_t fx_last_write_address(void) {
    return core.last_write;
}

uint32_t fx_last_write_size(void) {
    return core.last_write_size;
}

uint32_t fx_last_write_success(void) {
    return core.last_write_success ? 1 : 0;
}

uint32_t fx_lcd_ram_byte(uint32_t index) {
    if (index >= 384) return 0;

    unsigned row = index / 12;
    unsigned col = index % 12;

    return cfg.sfr[0x800u + row * 0x10u + col];
}

uint32_t fx_gp_register(uint32_t index) {
    if (index >= 16) return 0;
    return core.regs.gp[index];
}

uint32_t fx_ea(void) {
    return core.regs.ea;
}

uint32_t fx_er2(void) {
    return read_reg_er(&core, 2);
}

uint32_t fx_memory_at_ea(void) {
    return read_mem_data(
        &core,
        core.regs.dsr,
        core.regs.ea,
        2
    );
}

uint32_t fx_last_read_address(void) {
    return core.last_read;
}

uint32_t fx_last_read_size(void) {
    return core.last_read_size;
}

uint32_t fx_last_read_success(void) {
    return core.last_read_success ? 1 : 0;
}

/*
 * FX-5800P display RAM:
 * 32 Zeilen, je 12 verwendete Bytes.
 * Der Abstand zwischen den Zeilen beträgt 0x10 Bytes.
 * Segment 0, Startadresse 0x80E0.
 */
uint32_t fx_lcd_buffer_byte(uint32_t index) {
    if (index >= 384) return 0;

    unsigned row = index / 12u;
    unsigned col = index % 12u;

    return (uint32_t)read_mem_data(
        &core,
        0,
        0x80e0u + row * 0x10u + col,
        1
    );
}

uint32_t fx_lcd_buffer_nonzero_bytes(void) {
    uint32_t count = 0;

    for (unsigned row = 0; row < 32; ++row) {
        for (unsigned col = 0; col < 12; ++col) {
            uint32_t value = (uint32_t)read_mem_data(
                &core,
                0,
                0x80e0u + row * 0x10u + col,
                1
            );

            if (value != 0) {
                count++;
            }
        }
    }

    return count;
}

uint32_t fx_lcd_buffer_active_pixels(void) {
    uint32_t count = 0;

    for (unsigned row = 0; row < 32; ++row) {
        for (unsigned col = 0; col < 12; ++col) {
            uint8_t value = (uint8_t)read_mem_data(
                &core,
                0,
                0x80e0u + row * 0x10u + col,
                1
            );

            for (unsigned bit = 0; bit < 8; ++bit) {
                if (value & (1u << bit)) {
                    count++;
                }
            }
        }
    }

    return count;
}
