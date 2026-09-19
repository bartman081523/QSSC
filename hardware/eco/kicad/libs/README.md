# Local footprint libraries (curated snapshot)

The host has `kicad-cli` / pcbnew 10.0.6 installed **without** the standard
library packages, and the official KiCad `kicad-footprints` repository
contains **no** ESP32-S3-WROOM-1 footprint (it never was merged upstream)
and **no** BPW34 footprint.  This directory therefore carries a curated
snapshot of exactly the footprints this board needs, so the project is
self-contained and reproducible; `fp-lib-table` maps the nicknames.

| directory | source | note |
|-----------|--------|------|
| everything except `Espressif.pretty` | https://github.com/KiCad/kicad-footprints (master, fetched 2026-09-11) | verbatim single-file snapshot |
| `Espressif.pretty` | https://github.com/espressif/kicad-libraries (main, fetched 2026-09-11) | official Espressif land pattern for ESP32-S3-WROOM-1 |
| `OptoDevice.pretty` | KiCad master | `Osram_DIL2_4.3x4.65mm_P5.08mm` = the BPW34 DIL-2 photodiode package (5.08 mm lead pitch, per Vishay BPW34 datasheet / LCSC C85128) |

Footprint assignments that differ from the schematic's first guess:

- D4 (BPW34): `Diode_THT:D_BPW34` (does not exist) →
  `OptoDevice:Osram_DIL2_4.3x4.65mm_P5.08mm`
- U1 (ESP32-S3-WROOM-1): `RF_Module:ESP32-S3-WROOM-1` (does not exist
  upstream) → `Espressif:ESP32-S3-WROOM-1`