// eco_entropy.h — QSSC-ECO M1 entropy pipeline building blocks.
//
// Three stages, in the same order and with the same audit semantics as the
// FPGA chain (fpga/rtl/qrng_entropy.v + command_parser READ_RNG, PR #53/#54):
//
//   raw bits -> RawHealth (continuous health tests) -> VonNeumann (debias)
//            -> Conditioner (SHA-256 block conditioning, SP 800-90B style)
//
// The audit invariant carried over from PR #54 is preserved by construction:
//   kept <= raw/2
// because the von-Neumann extractor emits at most 1 bit per 2 raw bits and
// the conditioner emits 32 bytes per 48 input bytes (ratio 2/3, still below
// the raw/2 bound: kept <= raw * (1/2) * (2/3) = raw/3 < raw/2).
//
// Every cutoff is fixed BEFORE any bring-up measurement (plan G-gates,
// Anti-Sharpshooter). Constants and their provenance are documented inline.

#ifndef ECO_ENTROPY_H
#define ECO_ENTROPY_H

#include <stddef.h>
#include <stdint.h>

// ---------------------------------------------------------------------------
// Continuous health tests on the RAW bit stream (before debiasing).
//
// Three tests, all fail-closed (any alarm -> source rejected, ERR to host):
//
// 1. Repetition count (SP 800-90B §4.4.1):
//    cutoff C = 1 + ceil(log2(1/alpha)), alpha = 2^-20  ->  C = 21 bits.
//    Catches stuck-at sources (all-ones / all-zeros).
//
// 2. Adaptive proportion (SP 800-90B §4.4.2, binary alphabet):
//    window W = 32768 bits; cutoff = ceil(W/2 + z*sqrt(W)/2) with one-sided
//    normal approximation z = 5.0 (alpha = 2^-20):
//    ceil(16384 + 5.0*90.51) = 16837. Slightly STRICTER than the standard's
//    table value — chosen deliberately; re-check at bring-up (gate G1).
//    Catches heavily biased sources that escape the repetition test.
//
// 3. Lag-1 agreement (supplementary, two-sided):
//    window 4096 bits; agreement = P(bit[i] == bit[i-1]); mean 2048,
//    sigma = sqrt(4096)/2 = 32; cutoff |agreements - 2048| > 4*32 = 128,
//    i.e. alarm outside [1920, 2176]. Two-sided ON PURPOSE: catches both
//    sticky (excess agreement) and alternating (deficit) sources — the
//    alternating 0x55/0101 stream passes repetition AND proportion but is
//    flagged here. NOTE for S2/S3 bring-up: this gate runs on RAW bits; if a
//    measured analog source shows oversampling correlation below tau (G1),
//    re-scope to advisory before use — documented in docs/eco/DESIGN.md.
// ---------------------------------------------------------------------------

enum class EcoAlarm : uint8_t {
  NONE = 0,
  REPETITION,
  PROPORTION,
  LAG1,
};

class RawHealth {
 public:
  RawHealth() { reset(); }

  // Feed one raw bit. Returns the alarm state (NONE while healthy). After an
  // alarm the caller must reset() before feeding more bits.
  EcoAlarm feed(bool bit);

  // Fraction of ones over the most recently completed estimate window.
  double p1_window() const { return p1_val_; }

  uint32_t alarms_rep;      // repetition-count alarms since reset
  uint32_t alarms_prop;     // adaptive-proportion alarms since reset
  uint32_t alarms_lag1;     // lag-1 alarms since reset

  void reset();

 private:
  // repetition count
  bool rep_bit_;
  uint32_t rep_len_;

  // adaptive proportion
  uint32_t prop_window_;
  uint32_t prop_ones_;

  // lag-1
  bool lag_prev_;
  bool lag_has_;
  uint32_t lag_window_;
  uint32_t lag_agree_;

  // rolling bias estimate
  uint32_t p1_sum_;
  uint32_t p1_count_;
  double p1_val_;

  void clear_lag();
};

// ---------------------------------------------------------------------------
// Von-Neumann debiaser — FIRST-bit semantics, matching the software reference
// qssc.crypto.von_neumann_extract (01 -> 0, 10 -> 1; 00/11 discarded). The
// RTL uses the mirror image (keeps the second bit) — both are the classic
// 1951 debiaser and yield exactly unbiased bits given independence; the
// comment fix in PR #54 documents the relation. Bit-identical output is NOT
// required across the two implementations, only audit parity is.
// ---------------------------------------------------------------------------

class VonNeumann {
 public:
  VonNeumann() { reset(); }

  // Feed one raw bit. Returns true and writes the debiased bit when a valid
  // pair (01 or 10) was completed.
  bool feed(bool bit, bool* out);

  uint64_t raw_bits() const { return raw_; }
  uint64_t bits() const { return bits_; }

  void reset();

 private:
  bool have_prev_;
  bool prev_;
  uint64_t raw_;
  uint64_t bits_;
};

// ---------------------------------------------------------------------------
// SHA-256 block conditioner, SP 800-90B style: 48 debiased bytes in ->
// 32 bytes out (2:3 ratio — conditioning must COMPRESS to be an entropy
// source; 32->32 would be a bijection and gain nothing). Uses the mbedtls
// SHA-256 bundled with the Arduino-ESP32 core.
// ---------------------------------------------------------------------------

class Conditioner {
 public:
  static const size_t IN_BYTES = 48;
  static const size_t OUT_BYTES = 32;
  static const size_t IN_BITS = IN_BYTES * 8;

  Conditioner() { reset(); }

  // Push one debiased bit. Returns true and writes OUT_BYTES bytes to `out`
  // when a full 48-byte input block has been consumed.
  bool pushBit(bool bit, uint8_t out[OUT_BYTES]);

  // Number of debiased bits currently buffered (not yet conditioned).
  size_t pendingBits() const { return nbits_; }

  void reset();

 private:
  uint8_t buf_[IN_BYTES];
  size_t nbits_;  // bits packed so far, LSB-first within each byte
};

#endif  // ECO_ENTROPY_H