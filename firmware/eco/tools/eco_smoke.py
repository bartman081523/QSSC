#!/usr/bin/env python3
"""QSSC-ECO M1 smoke test over the serial dev protocol.

Checks, in order:
  1. ID          -> firmware identifies itself
  2. SELFTEST    -> all three injected degenerate streams rejected (gate G2)
  3. HEALTH      -> pipeline counters readable
  4. RNG n       -> hex payload + audit footer, kept <= raw/2 (gate G5 preview)
  5. quick stats on the payload: monobit bias + nibble chi-square
     (PREVIEW of gate G3 — the full 1 Mbit test suite lands in M4)

Usage:
    python eco_smoke.py [--port /dev/ttyACM1] [--bytes 4096]

Exit code 0 = all checks passed.
"""

from __future__ import annotations

import argparse
import math
import re
import sys
import time

import serial

FOOTER_RE = re.compile(r" (\d+) (\d+) 0$")


def read_line(ser: serial.Serial, timeout_s: float) -> str:
    deadline = time.monotonic() + timeout_s
    buf = bytearray()
    while time.monotonic() < deadline:
        if ser.in_waiting > 0:
            ch = ser.read(1)
            if ch == b"\n":
                return buf.decode("ascii", "replace").rstrip("\r")
            buf += ch
        else:
            time.sleep(0.005)
    raise TimeoutError(f"no line within {timeout_s}s, buffer={bytes(buf)!r}")


def command(ser: serial.Serial, cmd: str, timeout_s: float = 5.0) -> str:
    ser.reset_input_buffer()
    ser.write((cmd + "\n").encode("ascii"))
    ser.flush()
    return read_line(ser, timeout_s)


def nibble_chi2(data: bytes) -> tuple[float, str]:
    """Chi-square over the 16 nibble bins; df = 15."""
    counts = [0] * 16
    for b in data:
        counts[b >> 4] += 1
        counts[b & 0xF] += 1
    expected = sum(counts) / 16.0
    chi2 = sum((c - expected) ** 2 / expected for c in counts)
    verdict = "ok" if chi2 < 30.58 else "SUSPECT"  # df=15, p<1e-4 threshold
    return chi2, verdict


def main() -> int:
    ap = argparse.ArgumentParser(description="QSSC-ECO M1 smoke test")
    ap.add_argument("--port", default="/dev/ttyACM1")
    ap.add_argument("--bytes", type=int, default=4096,
                    help="payload size for the RNG check (max 4096)")
    args = ap.parse_args()
    n = min(args.bytes, 4096)

    ok = True

    with serial.Serial(args.port, 115200, timeout=0.1) as ser:
        # CH343: neutral handshake lines so we don't hold the board in reset.
        ser.dtr = False
        ser.rts = False
        time.sleep(0.3)
        ser.reset_input_buffer()

        banner = read_line(ser, 5.0)
        print(f"[banner] {banner}")

        ident = command(ser, "ID")
        print(f"[ID]     {ident}")
        ok &= ident.startswith("QSSC-ECO")

        selftest = command(ser, "SELFTEST")
        print(f"[SELFTEST] {selftest}")
        st_pass = "pass=1" in selftest
        ok &= st_pass

        health = command(ser, "HEALTH")
        print(f"[HEALTH] {health}")

        payload = None
        footer_raw = footer_kept = None
        for _ in range(3):  # up to 3 attempts if a health alarm fires
            reply = command(ser, f"RNG {n}", timeout_s=30.0)
            if reply.startswith("ERR "):
                print(f"[RNG]     {reply} (retrying)")
                continue
            m = FOOTER_RE.search(reply)
            if not m or len(reply) != n * 2 + len(m.group(0)):
                print(f"[RNG]     malformed reply (len={len(reply)}): {reply[:80]}…")
                ok = False
                break
            payload = bytes.fromhex(reply[: n * 2])
            footer_raw = int(m.group(1))
            footer_kept = int(m.group(2))
            print(f"[RNG]     {n} bytes ok, footer raw={footer_raw} kept={footer_kept}")
            break
        if payload is None:
            print("[RNG]     FAILED (no payload after retries)")
            return 1

        # G5 preview: kept <= raw/2, device-reported.
        if footer_kept * 2 > footer_raw:
            print(f"[AUDIT]   FAILED: kept({footer_kept}) > raw/2({footer_raw / 2})")
            ok = False
        else:
            print(f"[AUDIT]   ok: kept <= raw/2 (kept/raw = {footer_kept / footer_raw:.4f})")

        # Quick stats (G3 preview — NOT the full gate).
        ones = sum(bin(b).count("1") for b in payload)
        bits = len(payload) * 8
        p1 = ones / bits
        z = abs(p1 - 0.5) / (0.5 / math.sqrt(bits))
        verdict_p1 = "ok" if z < 4.0 else "SUSPECT"
        print(f"[STATS]   monobit p1={p1:.4f} (z={z:.2f}) {verdict_p1}")
        chi2, verdict_chi = nibble_chi2(payload)
        print(f"[STATS]   nibble chi2={chi2:.1f} (df=15) {verdict_chi}")
        ok &= verdict_p1 == "ok" and verdict_chi == "ok"

    print(f"[RESULT]  {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())