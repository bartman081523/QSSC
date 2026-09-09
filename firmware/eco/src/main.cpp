// main.cpp — QSSC-ECO EntropyCore, M1 firmware (safe-path QRNG prototype).
//
// Plan: docs/eco/DESIGN.md (fork plan ~/.claude/plans/qssc-fork-eco-qrng.md).
// This MVP exercises the ENTIRE software chain on the ESP32-S3 devkit with
// the only source available without analog hardware: S4 (Espressif hardware
// RNG). S1 (ring-oscillator jitter), S2 (Zener avalanche) and S3 (shot-noise
// photodiode) are wired on the M2 board; the health/conditioning stages are
// source-agnostic, so M3/M4 do not change this file's pipeline — only the
// capture layer grows.
//
// S4 honesty note (plan §2.1): the ESP32 hardware RNG is a documented FALLBACK.
// bootloader_random_enable() adds ADC/SAR entropy so esp_random() yields true
// random output WITHOUT enabling WiFi/BT; per Espressif's TRNG docs the
// hardware RNG is only guaranteed true-random while those entropy sources
// (or the RF clocks) run. This firmware never enables WiFi/BT and treats S4
// as the bring-up source — never the production source (that is S3 + S1/S2).
//
// Line protocol on UART0 @ 115200 (M1 dev protocol; READ_RNG API parity
// lands in M4 — the footer already keeps the PR-#54 audit semantics):
//   ID            -> identity + active sources + conditioner spec
//   RNG <n>       -> one line of n bytes as uppercase hex, then the audit
//                    footer " <raw> <kept> 0\n": raw = raw source bits fed,
//                    kept = delivered bits (n*8), last field host-derived.
//                    kept <= raw/2 holds by construction (see eco_entropy.h).
//                    On a health alarm: "ERR HEALTH_<KIND>\n" — never a
//                    silent retry, never a hang (watchdog semantics of #54).
//   HEALTH        -> alarm counters + rolling bias estimate p1
//   STAT          -> uptime, request counters
//   SELFTEST      -> gate G2 on-device: feeds 0xFF / 0x00 / 0x55 bitstreams
//                    through an ISOLATED pipeline instance; all three MUST
//                    be rejected (stuck-at -> repetition, alternating -> lag-1)
//   HELP          -> command list

#include <Arduino.h>

#include <stdio.h>
#include <string.h>

#include "bootloader_random.h"
#include "esp_system.h"

#include "eco_entropy.h"

static const char* FIRMWARE_ID = "QSSC-ECO v0.1";
static const uint16_t PROTOCOL_MAX_N = 4096;

static RawHealth g_health;
static VonNeumann g_vn;
static Conditioner g_cond;
static uint8_t g_block[Conditioner::OUT_BYTES];

// Global audit counters (raw/vn bits are per-request in the footer; these are
// lifetime totals for HEALTH/STAT).
static uint64_t g_raw_bits;
static uint64_t g_vn_bits;
static uint32_t g_reqs_ok;
static uint32_t g_reqs_err;

static const char* alarm_name(EcoAlarm a) {
  switch (a) {
    case EcoAlarm::REPETITION:
      return "HEALTH_REP";
    case EcoAlarm::PROPORTION:
      return "HEALTH_AP";
    case EcoAlarm::LAG1:
      return "HEALTH_LAG1";
    default:
      return "NONE";
  }
}

// Generate n bytes through health -> von-Neumann -> conditioner. Returns
// EcoAlarm::NONE on success; on a health alarm returns the alarm kind
// (caller reports ERR and resets the pipeline). *raw_out receives the number
// of raw source bits consumed for this request.
static EcoAlarm eco_rng_bytes(size_t n, uint8_t* out, uint64_t* raw_out) {
  const size_t blocks = (n + Conditioner::OUT_BYTES - 1) / Conditioner::OUT_BYTES;
  size_t need = blocks * Conditioner::OUT_BYTES;
  uint8_t* p = out;
  uint64_t raw = 0;

  while (need > 0) {
    const uint32_t w = esp_random();
    raw += 32;
    for (int i = 0; i < 32; i++) {
      const bool bit = ((w >> i) & 1u) != 0;
      const EcoAlarm alarm = g_health.feed(bit);
      if (alarm != EcoAlarm::NONE) {
        *raw_out = raw;
        return alarm;
      }
      bool dbit;
      if (g_vn.feed(bit, &dbit)) {
        if (g_cond.pushBit(dbit, g_block)) {
          const size_t take = (need < Conditioner::OUT_BYTES) ? need
                                                              : Conditioner::OUT_BYTES;
          memcpy(p, g_block, take);
          p += take;
          need -= take;
        }
      }
    }
  }
  *raw_out = raw;
  return EcoAlarm::NONE;
}

// G2 on-device: feed a synthetic repeating bit pattern through an ISOLATED
// pipeline instance; it must trip a health alarm before 8192 raw bits. The
// debiaser/conditioner stages are exercised too, but VN itself must NOT be
// trusted to detect correlated input (issue #46) — the raw-bit gate does it.
static bool selftest_pattern(uint8_t pattern, EcoAlarm* caught) {
  RawHealth h;
  VonNeumann vn;
  Conditioner c;
  uint8_t sink[Conditioner::OUT_BYTES];

  for (int k = 0; k < 8192; k++) {
    const bool bit = ((pattern >> (7 - (k & 7))) & 1u) != 0;  // MSB-first
    const EcoAlarm a = h.feed(bit);
    if (a != EcoAlarm::NONE) {
      *caught = a;
      return true;
    }
    bool dbit;
    if (vn.feed(bit, &dbit)) {
      (void)c.pushBit(dbit, sink);
    }
  }
  *caught = EcoAlarm::NONE;
  return false;
}

static void reset_pipeline() {
  g_health.reset();
  g_vn.reset();
  g_cond.reset();
}

static void print_uptime() {
  Serial.printf("%lu", (unsigned long)millis());
}

static void dispatch_line(char* line) {
  // uppercase in place
  for (char* c = line; *c; c++) {
    if (*c >= 'a' && *c <= 'z') {
      *c -= 32;
    }
  }

  if (strcmp(line, "ID") == 0) {
    Serial.printf("%s s1=off s2=off s3=off s4=on vn=first-bit cond=sha256-48to32\n",
                  FIRMWARE_ID);
    return;
  }
  if (strcmp(line, "HELP") == 0) {
    Serial.println("ID | RNG <n> 1..4096 | HEALTH | STAT | SELFTEST | HELP");
    return;
  }
  if (strcmp(line, "STAT") == 0) {
    Serial.print("STAT uptime_ms=");
    print_uptime();
    Serial.printf(" reqs_ok=%lu reqs_err=%lu", (unsigned long)g_reqs_ok,
                  (unsigned long)g_reqs_err);
    Serial.println();
    return;
  }
  if (strcmp(line, "HEALTH") == 0) {
    Serial.printf(
        "HEALTH raw_bits=%llu vn_bits=%llu rep=%lu ap=%lu lag1=%lu p1=%.4f\n",
        (unsigned long long)g_raw_bits, (unsigned long long)g_vn.bits(),
        (unsigned long)g_health.alarms_rep, (unsigned long)g_health.alarms_prop,
        (unsigned long)g_health.alarms_lag1, g_health.p1_window());
    return;
  }
  if (strcmp(line, "SELFTEST") == 0) {
    // G2: 0xFF (stuck-at-1, rep), 0x00 (stuck-at-0, rep), 0x55 (alternating,
    // lag-1). A stream that is NOT rejected is a gate failure -> FAIL.
    EcoAlarm caught;
    bool ff = selftest_pattern(0xFF, &caught);
    EcoAlarm a_ff = caught;
    bool z00 = selftest_pattern(0x00, &caught);
    EcoAlarm a_00 = caught;
    bool x55 = selftest_pattern(0x55, &caught);
    EcoAlarm a_55 = caught;
    const bool pass = ff && z00 && x55;
    Serial.printf("SELFTEST ff=%s(a=%s) 00=%s(a=%s) 55=%s(a=%s) pass=%d\n",
                  ff ? "REJECT" : "PASS-THRU", alarm_name(a_ff),
                  z00 ? "REJECT" : "PASS-THRU", alarm_name(a_00),
                  x55 ? "REJECT" : "PASS-THRU", alarm_name(a_55), pass ? 1 : 0);
    return;
  }
  if (strncmp(line, "RNG ", 4) == 0) {
    const long n_req = strtol(line + 4, NULL, 10);
    if (n_req < 1 || n_req > PROTOCOL_MAX_N) {
      Serial.printf("ERR N_RANGE (1..%u)\n", (unsigned)PROTOCOL_MAX_N);
      g_reqs_err++;
      return;
    }
    static uint8_t outbuf[PROTOCOL_MAX_N];
    uint64_t raw = 0;
    const EcoAlarm alarm = eco_rng_bytes((size_t)n_req, outbuf, &raw);
    if (alarm != EcoAlarm::NONE) {
      // Fail closed: no partial output, ERR instead of a hang (#54 watchdog
      // semantics). Pipeline is reset so the next request starts clean.
      reset_pipeline();
      g_reqs_err++;
      Serial.printf("ERR %s\n", alarm_name(alarm));
      return;
    }
    for (size_t i = 0; i < (size_t)n_req; i++) {
      Serial.printf("%02X", outbuf[i]);
    }
    // Audit footer (PR #54 parity, device-reported kept; rate host-derived).
    Serial.printf(" %llu %llu 0\n", (unsigned long long)raw,
                  (unsigned long long)((size_t)n_req * 8));
    g_raw_bits += raw;
    g_reqs_ok++;
    return;
  }
  if (line[0] != '\0') {
    Serial.println("ERR CMD");
    g_reqs_err++;
  }
}

static char g_line[64];
static size_t g_line_len = 0;

void setup() {
  // S4 fallback: make esp_random() true-random without WiFi/BT (ADC/SAR
  // entropy). Never disable-then-enable WiFi here — the caveat stays valid.
  bootloader_random_enable();

  Serial.begin(115200);
  delay(200);
  Serial.println();
  Serial.printf("%s ready (M1: S4-only, health gate + VN + sha256-48to32)\n",
                FIRMWARE_ID);
  Serial.println("READY");
}

void loop() {
  while (Serial.available() > 0) {
    const char ch = (char)Serial.read();
    if (ch == '\r') {
      continue;
    }
    if (ch == '\n') {
      g_line[g_line_len] = '\0';
      if (g_line_len > 0) {
        dispatch_line(g_line);
      }
      g_line_len = 0;
      continue;
    }
    if (g_line_len < 63) {
      g_line[g_line_len++] = ch;
    } else {
      g_line_len = 0;  // overflow -> discard line
    }
  }
}