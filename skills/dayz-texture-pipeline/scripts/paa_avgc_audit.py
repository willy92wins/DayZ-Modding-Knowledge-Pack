#!/usr/bin/env python3
"""Read-only PAA header auditor (AVGC pre-swizzle medians & SWIZ tags) vs vanilla DZ\\weapons ranges.

Detects the common EFT/Unity port bug where _smdi packs G = B = _SpecMap luminance (e.g. G ~ 136-151),
producing plastic-looking firearms even when rvmat specular[] is set to vanilla values.

Usage:
    python paa_avgc_audit.py <path_to_data_or_mod>
    python paa_avgc_audit.py <path_to_data_or_mod> --json
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

EXPECTED_SWIZ = {
    "_nohq": "05 04 02 03",
    "_smdi": "08 08 02 03",
    "_as": "08 08 02 08",
}

# Vanilla DZ\\weapons AVGC p10..p90 reference ranges (weapon-texturing.md, 2026-12-07).
VANILLA_RANGES = {
    "_co_luma": (36.0, 102.0, 54.0),
    "_smdi_g": (23.0, 84.0, 46.0),
    "_smdi_b": (50.0, 167.0, 101.0),
    "_as_g": (126.0, 228.0, 186.0),
}


def read_paa_header(path: Path) -> dict | None:
    try:
        raw = path.read_bytes()
    except OSError:
        return None
    if len(raw) < 20:
        return None
    fmt = struct.unpack_from("<H", raw, 0)[0]
    off = 2
    swiz = None
    avgc = None
    while off + 12 <= len(raw):
        if raw[off : off + 4] != b"GGAT":
            break
        tag = raw[off + 4 : off + 8]
        length = struct.unpack_from("<I", raw, off + 8)[0]
        if off + 12 + length > len(raw):
            break
        payload = raw[off + 12 : off + 12 + length]
        if tag == b"ZIWS" and len(payload) >= 4:
            swiz = payload[:4].hex(" ")
        elif tag == b"CGVA" and len(payload) >= 4:
            b, g, r, a = payload[0], payload[1], payload[2], payload[3]
            avgc = (r, g, b, a)
        off += 12 + length
    return {"fmt": f"0x{fmt:04x}", "swiz": swiz, "avgc": avgc}


def stats(vals: list[float]) -> dict | None:
    if not vals:
        return None
    sv = sorted(vals)
    return {
        "n": len(sv),
        "p10": round(sv[int(len(sv) * 0.10)], 1),
        "p50": round(sv[len(sv) // 2], 1),
        "p90": round(sv[min(len(sv) - 1, int(len(sv) * 0.90))], 1),
    }


def audit(base: Path) -> dict:
    co_luma: list[float] = []
    smdi_g: list[float] = []
    smdi_b: list[float] = []
    smdi_gb_equal = 0
    smdi_total = 0
    as_g: list[float] = []
    nohq_r: list[float] = []
    nohq_g: list[float] = []
    nohq_b: list[float] = []
    bad_swiz = {"_nohq": 0, "_smdi": 0, "_as": 0}

    for p in sorted(base.rglob("*.paa")):
        name = p.name.lower()
        key = next((s[:-4] for s in ("_co.paa", "_nohq.paa", "_smdi.paa", "_as.paa") if name.endswith(s)), None)
        if not key:
            continue
        hdr = read_paa_header(p)
        if not hdr:
            continue
        if key in EXPECTED_SWIZ and hdr["swiz"] != EXPECTED_SWIZ[key]:
            bad_swiz[key] += 1
        avgc = hdr["avgc"]
        if not avgc:
            continue
        r, g, b, _a = avgc
        if key == "_co":
            co_luma.append(0.2126 * r + 0.7152 * g + 0.0722 * b)
        elif key == "_smdi":
            smdi_total += 1
            smdi_g.append(g)
            smdi_b.append(b)
            if abs(g - b) <= 1:
                smdi_gb_equal += 1
        elif key == "_as":
            as_g.append(g)
        elif key == "_nohq":
            nohq_r.append(r)
            nohq_g.append(g)
            nohq_b.append(b)

    res = {
        "root": str(base),
        "_co_luma": stats(co_luma),
        "_smdi_g": stats(smdi_g),
        "_smdi_b": stats(smdi_b),
        "_smdi_gb_equal": smdi_gb_equal,
        "_smdi_total": smdi_total,
        "_as_g": stats(as_g),
        "_nohq_r": stats(nohq_r),
        "_nohq_g": stats(nohq_g),
        "_nohq_b": stats(nohq_b),
        "bad_swiz": bad_swiz,
        "warnings": [],
    }
    if res["_smdi_g"] and res["_smdi_g"]["p50"] > VANILLA_RANGES["_smdi_g"][1]:
        res["warnings"].append(
            f"_smdi G median {res['_smdi_g']['p50']} exceeds vanilla p90 ({VANILLA_RANGES['_smdi_g'][1]}) "
            "— weapons will likely look plastic even with vanilla specular[]."
        )
    if smdi_total > 0 and smdi_gb_equal / smdi_total > 0.5:
        res["warnings"].append(
            f"{smdi_gb_equal}/{smdi_total} _smdi maps have G == B (common Unity/EFT _SpecMap copy bug). "
            "Scale G (specular intensity) independently of B (gloss)."
        )
    for k, cnt in bad_swiz.items():
        if cnt:
            res["warnings"].append(f"{cnt} {k}.paa files have unexpected SWIZ tag (expected {EXPECTED_SWIZ[k]}).")
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("path", type=Path, help="Mod or data directory containing .paa files")
    ap.add_argument("--json", action="store_true", help="Print JSON output")
    ap.add_argument("--check", action="store_true", help="Exit 1 if any warning is reported (CI gate)")
    args = ap.parse_args()

    if not args.path.exists():
        print(f"ERROR: path does not exist: {args.path}", file=sys.stderr)
        return 1

    res = audit(args.path)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"PAA AVGC Audit: {res['root']}")
        for key in ("_co_luma", "_smdi_g", "_smdi_b", "_as_g", "_nohq_r", "_nohq_g", "_nohq_b"):
            st = res[key]
            if st:
                ref = f"  (vanilla p50={VANILLA_RANGES[key][2]}, p10-p90={VANILLA_RANGES[key][0]}-{VANILLA_RANGES[key][1]})" if key in VANILLA_RANGES else ""
                print(f"  {key:9s}: n={st['n']:4d} p50={st['p50']:5.1f} (p10={st['p10']:5.1f} - p90={st['p90']:5.1f}){ref}")
        print(f"  _smdi G==B: {res['_smdi_gb_equal']}/{res['_smdi_total']}")
        print(f"  bad SWIZ  : {res['bad_swiz']}")
        for w in res["warnings"]:
            print(f"  WARNING   : {w}")
    if args.check and res["warnings"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
