// eco_entropy.cpp — QSSC-ECO M1 entropy pipeline implementation.
// Constants and provenance: see eco_entropy.h and docs/eco/DESIGN.md.

#include "eco_entropy.h"

#include <string.h>

#include "mbedtls/sha256.h"

// ---------------------------------------------------------------------------
// RawHealth
// ---------------------------------------------------------------------------

void RawHealth::clear_lag() {
  lag_window_ = 0;
  lag_agree_ = 0;
}

void RawHealth::reset() {
  alarms_rep = 0;
  alarms_prop = 0;
  alarms_lag1 = 0;

  rep_bit_ = false;
  rep_len_ = 0;

  prop_window_ = 0;
  prop_ones_ = 0;

  lag_has_ = false;
  clear_lag();

  p1_sum_ = 0;
  p1_count_ = 0;
  p1_val_ = 0.5;
}

EcoAlarm RawHealth::feed(bool bit) {
  // 1. Repetition count: cutoff 21 identical bits in a row.
  if (rep_len_ > 0 && bit == rep_bit_) {
    rep_len_++;
  } else {
    rep_bit_ = bit;
    rep_len_ = 1;
  }
  if (rep_len_ >= 21) {
    alarms_rep++;
    rep_len_ = 0;
    return EcoAlarm::REPETITION;
  }

  // 2. Adaptive proportion: window 32768, ones cutoff 16837.
  prop_window_++;
  if (bit) {
    prop_ones_++;
  }
  if (prop_window_ >= 32768) {
    if (prop_ones_ > 16837) {
      alarms_prop++;
      prop_window_ = 0;
      prop_ones_ = 0;
      return EcoAlarm::PROPORTION;
    }
    prop_window_ = 0;
    prop_ones_ = 0;
  }

  // 3. Lag-1 agreement, two-sided, window 4096, cutoff |agree-2048| > 128.
  if (lag_has_) {
    lag_window_++;
    if (bit == lag_prev_) {
      lag_agree_++;
    }
    if (lag_window_ >= 4096) {
      uint32_t agree = lag_agree_;
      clear_lag();
      if (agree + 128 < 2048 || agree > 2048 + 128) {
        alarms_lag1++;
        return EcoAlarm::LAG1;
      }
    }
    lag_prev_ = bit;
  } else {
    lag_prev_ = bit;
    lag_has_ = true;
  }

  // Rolling bias estimate over 8192-bit windows (reporting only).
  p1_sum_ += bit ? 1 : 0;
  p1_count_++;
  if (p1_count_ >= 8192) {
    p1_val_ = (double)p1_sum_ / (double)p1_count_;
    p1_sum_ = 0;
    p1_count_ = 0;
  }

  return EcoAlarm::NONE;
}

// ---------------------------------------------------------------------------
// VonNeumann
// ---------------------------------------------------------------------------

void VonNeumann::reset() {
  have_prev_ = false;
  prev_ = false;
  raw_ = 0;
  bits_ = 0;
}

bool VonNeumann::feed(bool bit, bool* out) {
  raw_++;
  if (!have_prev_) {
    prev_ = bit;
    have_prev_ = true;
    return false;
  }
  have_prev_ = false;
  // First-bit semantics: 01 -> 0, 10 -> 1 (00/11 discarded). This is the
  // software-reference map; the RTL mirror image differs only in inversion.
  if (prev_ != bit) {
    (*out) = bit;  // 01 -> bit=0, 10 -> bit=1
    bits_++;
    return true;
  }
  return false;
}

// ---------------------------------------------------------------------------
// Conditioner
// ---------------------------------------------------------------------------

void Conditioner::reset() {
  memset(buf_, 0, sizeof(buf_));
  nbits_ = 0;
}

bool Conditioner::pushBit(bool bit, uint8_t out[OUT_BYTES]) {
  buf_[nbits_ >> 3] |= (bit ? 1u : 0u) << (nbits_ & 7);
  nbits_++;
  if (nbits_ < IN_BITS) {
    return false;
  }
  mbedtls_sha256(buf_, IN_BYTES, out, 0 /* not HMAC */);
  nbits_ = 0;
  memset(buf_, 0, sizeof(buf_));
  return true;
}