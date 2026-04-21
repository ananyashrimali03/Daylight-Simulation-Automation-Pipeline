"""
Full factorial simulation matrix for daylight study.
Output: simulation_matrix_FF192.csv (same directory as this script).
"""

from __future__ import annotations

import csv
import os
from collections import Counter
from itertools import product

unit_depths = [35, 45, 55, 60]
orientations = ["N", "S", "E", "W"]
shading_depths = [0, 1, 2]
ceiling_reflectances = [0.70, 0.85]
glazing_products = [
    {"product": "Solarban_70", "vt": 0.64, "shgc": 0.27, "u": 1.63},
    {"product": "Solarban_72", "vt": 0.70, "shgc": 0.24, "u": 1.60},
]

shelf_z_ft = 7.0
internal_surface_refl = 0.50

FIELDNAMES = [
    "config_id",
    "orientation",
    "unit_depth_ft",
    "shading_depth_ft",
    "shelf_z_ft",
    "ceiling_reflectance",
    "internal_surface_refl",
    "glazing_product",
    "glazing_vt",
    "glazing_shgc",
    "glazing_U",
]

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_PATH = os.path.join(SCRIPT_DIR, "simulation_matrix_FF192.csv")


def main() -> None:
    rows: list[dict] = []
    k = 1
    for ud, ori, sd, cr, gz in product(
        unit_depths,
        orientations,
        shading_depths,
        ceiling_reflectances,
        glazing_products,
    ):
        rows.append(
            {
                "config_id": "FF{:03d}".format(k),
                "orientation": ori,
                "unit_depth_ft": ud,
                "shading_depth_ft": sd,
                "shelf_z_ft": shelf_z_ft,
                "ceiling_reflectance": cr,
                "internal_surface_refl": internal_surface_refl,
                "glazing_product": gz["product"],
                "glazing_vt": gz["vt"],
                "glazing_shgc": gz["shgc"],
                "glazing_U": gz["u"],
            }
        )
        k += 1

    assert len(rows) == 192

    with open(OUTPUT_PATH, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)

    print("Total rows: {}".format(len(rows)))
    print("Saved to: {}".format(OUTPUT_PATH))
    print()

    c_ori = Counter(r["orientation"] for r in rows)
    c_depth = Counter(r["unit_depth_ft"] for r in rows)
    c_shade = Counter(r["shading_depth_ft"] for r in rows)
    c_ceil = Counter(r["ceiling_reflectance"] for r in rows)
    c_glz = Counter(r["glazing_product"] for r in rows)

    print("Rows per orientation (expect 48 each):")
    for o in sorted(c_ori.keys()):
        print("  {}: {}".format(o, c_ori[o]))

    print("\nRows per unit_depth_ft (expect 48 each):")
    for d in sorted(c_depth.keys()):
        print("  {}: {}".format(d, c_depth[d]))

    print("\nRows per shading_depth_ft (expect 64 each):")
    for s in sorted(c_shade.keys()):
        print("  {}: {}".format(s, c_shade[s]))

    print("\nRows per ceiling_reflectance (expect 96 each):")
    for c in sorted(c_ceil.keys()):
        print("  {}: {}".format(c, c_ceil[c]))

    print("\nRows per glazing_product (expect 96 each):")
    for g in sorted(c_glz.keys()):
        print("  {}: {}".format(g, c_glz[g]))

    print()
    print("Glazing product integrity check:")
    ok = True
    for r in rows:
        vt = float(r["glazing_vt"])
        prod = r["glazing_product"]
        shgc = float(r["glazing_shgc"])
        uval = float(r["glazing_U"])
        if vt == 0.64:
            if not (prod == "Solarban_70" and shgc == 0.27 and uval == 1.63):
                ok = False
                break
        elif vt == 0.70:
            if not (prod == "Solarban_72" and shgc == 0.24 and uval == 1.60):
                ok = False
                break
        else:
            ok = False
            break

    print("PASS" if ok else "FAIL")


if __name__ == "__main__":
    main()
