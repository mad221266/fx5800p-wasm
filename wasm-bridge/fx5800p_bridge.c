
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
static uint8_t lcd_ram[32][96];

static uint32_t lcd_write_count;
static uint32_t sfr_write_count;
static uint32_t sfr_max_value;

static bool pressed[8][8];

/* Entspricht dem int_timer des Originalemulators. */
static uint8_t int_timer;

static struct fx_trace_entry trace_buffer[FX_TRACE_MAX];
static uint32_t trace_count;

struct fx_interrupt {
    uint8_t sfr;
    uint8_t bit;
    uint8_t vector;
    uint8_t enable_sfr;
    uint8_t enable_bit;
};

/*
 * Interrupt-Tabelle des Originalemulators für
 * Hardware-ID 2 / FX-5800P.
 *
 * enable_sfr = 0xff bedeutet: keine zusätzliche
 * Freigabebit-Prüfung.
 */
static const struct fx_interrupt interrupt_table[] = {
    {0x14, 0, 0x08, 0xff, 0},
    {0x14, 1, 0x0a, 0x10, 1},
    {0x14, 2, 0x0c, 0x10, 2},
    {0x14, 3, 0x0e, 0x10, 3},
    {0x14, 4, 0x10, 0x10, 4},
    {0x14, 5, 0x12, 0x10, 5},
    {0x14, 6, 0x14, 0x10, 6},
    {0x14, 7, 0x16, 0x10, 7},

    {0x15, 0, 0x18, 0x11, 0},
    {0x15, 1, 0x1a, 0x11, 1},
    {0x15, 2, 0x1c, 0x11, 2},
    {0x15, 3, 0x1e, 0x11, 3},
    {0x15, 4, 0x20, 0x11, 4},
    {0x15, 5, 0x22, 0x11, 5},
    {0x15, 6, 0x24, 0x11, 6},
    {0x15, 7, 0x26, 0x11, 7}
};

static uint32_t read_lcd_byte(unsigned row, unsigned col) {
    if (row >= 32 || col >= 12) return 0;

    return (uint32_t)read_mem_data(
        &core,
        0,
        0x80e0u + row * 0x10u + col,
        1
    );
}

static void clear_lcd_diagnostics(void) {
    memset(lcd, 0, sizeof(lcd));
    memset(lcd_sfr, 0, sizeof(lcd_sfr));
    memset(lcd_ram, 0, sizeof(lcd_ram));

    lcd_write_count = 0;
    sfr_write_count = 0;
    sfr_max_value = 0;
}

/*
 * FX-5800P-LCD-RAM:
 * Segment 0, Startadresse 0x80E0.
 * 32 Zeilen mit jeweils 12 Nutzbytes.
 * Zeilenabstand 0x10 Bytes.
 */
static void refresh_lcd_from_ram(void) {
    for (unsigned y = 0; y < 32; ++y) {
        for (unsigned byte_x = 0; byte_x < 12; ++byte_x) {
            uint8_t value =
                (uint8_t)read_lcd_byte(y, byte_x);

            for (unsigned b = 0; b < 8; ++b) {
                uint8_t pixel =
                    (value & (1u << (7u - b))) ? 3 : 0;

                lcd_ram[y][byte_x * 8u + b] = pixel;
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

static uint8_t lcd_write_sfr(uint16_t addr, uint8_t value) {
    if (addr < 0x0800 || addr >= 0x0a00) {
        return value;
    }

    unsigned relative = (unsigned)addr - 0x0800u;
    unsigned row = relative / 0x10u;
    unsigned byte_col = relative % 0x10u;

    if (row >= 32u || byte_col >= 12u) {
        return value;
    }

    unsigned x = byte_col * 8u;

    for (unsigned bit = 0; bit < 8u; ++bit) {
        uint8_t pixel =
            (value & (1u << (7u - bit))) ? 3u : 0u;

        lcd_sfr[row][x + bit] = pixel;
        lcd[row][x + bit] = pixel;
    }

    lcd_write_count++;
    sfr_write_count++;

    if (value > sfr_max_value) {
        sfr_max_value = value;
    }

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

/*
 * Tastaturabfrage wie im Original:
 * Im normalen ko_mode wird KO aus SFR 44H invertiert.
 * Das Ergebnis wird in SFR 40H abgelegt.
 */
static void update_keyboard(void) {
    uint8_t ko = cfg.sfr[0x44] ^ 0xff;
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

/* Liefert wie find_bit() im Original das niedrigste gesetzte Bit. */
static uint8_t find_lowest_set_bit(uint8_t value) {
    for (uint8_t bit = 0; bit < 8; ++bit) {
        if (value & (1u << bit)) {
            return bit;
        }
    }

    return 0;
}

static const struct fx_interrupt *find_interrupt(
    uint8_t sfr,
    uint8_t bit
) {
    for (unsigned i = 0;
         i < sizeof(interrupt_table) / sizeof(interrupt_table[0]);
         ++i) {
        if (interrupt_table[i].sfr == sfr &&
            interrupt_table[i].bit == bit) {
            return &interrupt_table[i];
        }
    }

    return NULL;
}

/*
 * Entspricht raise_int() im Originalemulator.
 */
static void raise_interrupt(uint8_t irq_sfr, uint8_t bit) {
    const struct fx_interrupt *irq =
        find_interrupt(irq_sfr, bit);

    if (irq == NULL) {
        return;
    }

    bool cond = true;

    if (irq->enable_sfr != 0xff) {
        cond =
            (cfg.sfr[irq->enable_sfr] &
             (1u << irq->enable_bit)) != 0;
    }

    uint8_t level = (irq->vector == 0x08) ? 2 : 1;

    uint8_t mie = (level == 1)
        ? (uint8_t)(level & (1u << 3))
        : 1;

    bool priority_ok =
        ((core.regs.psw & 3) >= level) || (level == 2);

    if (cond && priority_ok && mie) {
        cfg.sfr[irq_sfr] &= (uint8_t)~(1u << bit);

        core.regs.elr[level - 1] = core.regs.pc;
        core.regs.ecsr[level - 1] = core.regs.csr;
        core.regs.epsw[level - 1] = core.regs.psw;

        if (level == 2) {
            core.regs.psw &= 0xfc;
        } else {
            core.regs.psw &= 0xf4;
        }

        core.regs.psw |= level;

        core.regs.csr = 0;
        core.regs.pc = read_mem_code(
            &core,
            0,
            irq->vector,
            2
        );

        int_timer = 2;
    }
}

/*
 * Entspricht check_ints() im Original:
 * Für den FX-5800P werden nur SFR 14H und 15H geprüft.
 * Pro Register wird genau ein niedrigstes gesetztes Bit
 * an raise_int() übergeben.
 */
static void check_interrupts(void) {
    for (uint8_t irq = 0x14; irq < 0x16; ++irq) {
        uint8_t pending = cfg.sfr[irq];

        if (pending == 0) {
            continue;
        }

        uint8_t bit = find_lowest_set_bit(pending);
        raise_interrupt(irq, bit);
    }
}

/*
 * Wird nach jedem normalen CPU-Schritt aufgerufen.
 * Die Sperrzeit entspricht dem int_timer im Original.
 */
static void update_interrupts(void) {
    if (int_timer == 0) {
        check_interrupts();
    }

    if (int_timer != 0) {
        int_timer--;
    }
}

static void reset_fx_core(void) {
    u8_reset(&core);
    write_mem_data(&core, 4, 0x7ffe, 2, 0x44ff);

    memset(pressed, 0, sizeof(pressed));
    int_timer = 0;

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
    int_timer = 0;

    cfg.hwid = 2;
    cfg.real_hw = false;
    cfg.ko_mode = true;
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

    for (unsigned addr = 0x41; addr <= 0x44; ++addr) {
        cfg.sfr_write[addr] = sfr_store;
    }

    cfg.sfr_write[0x46] = keep_four;

    for (unsigned row = 0; row < 32u; ++row) {
        for (unsigned col = 0; col < 12u; ++col) {
            unsigned sfr_addr =
                0x0800u + row * 0x10u + col;

            cfg.sfr_write[sfr_addr] = lcd_write_sfr;
        }
    }

    cfg.sfr_write[0x30] = mask_3_bits;
    cfg.sfr_write[0x31] = mask_3_bits;
    cfg.sfr_write[0x32] = mask_5_bits;
    cfg.sfr_write[0x33] = mask_3_bits;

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
        update_interrupts();
        refresh_lcd_from_ram();
    }
}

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
        update_interrupts();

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

        refresh_lcd_from_ram();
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

    return read_lcd_byte(row, col);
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

uint32_t fx_lcd_buffer_byte(uint32_t index) {
    if (index >= 384) return 0;

    unsigned row = index / 12u;
    unsigned col = index % 12u;

    return read_lcd_byte(row, col);
}

uint32_t fx_lcd_buffer_nonzero_bytes(void) {
    uint32_t count = 0;

    for (unsigned row = 0; row < 32; ++row) {
        for (unsigned col = 0; col < 12; ++col) {
            if (read_lcd_byte(row, col) != 0) {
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
            uint8_t value =
                (uint8_t)read_lcd_byte(row, col);

            for (unsigned bit = 0; bit < 8; ++bit) {
                if (value & (1u << bit)) {
                    count++;
                }
            }
        }
    }

    return count;
}
