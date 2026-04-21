import csv
import math
import random

# ═══════════════════════════════════════════════════════════
# Reproducibility
# ═══════════════════════════════════════════════════════════

SEED = 42

# ═══════════════════════════════════════════════════════════
# Parameter levels (5 LHS factors after glazing -> WWR swap)
# ═══════════════════════════════════════════════════════════

orientations = ["N", "S", "E", "W"]  # 50 rows each via stratification
unit_depths_ft = [25, 30, 35, 40, 45, 55]
wwr_levels = [0.30, 0.40, 0.55, 0.70]
shading_depths_shelf = [1, 2, 3, 4]
ceiling_refls = [0.70, 0.85]

# Fixed glazing (single product)
GLAZING_PRODUCT = "Solarban_72"
GLAZING_VT = 0.70
GLAZING_SHGC = 0.24
GLAZING_U = 1.60

SHELF_HEIGHT_FT = 7.0
WALL_REFL = 0.50

OUTPUT_PATH = "simulation_matrix_LHS200_v2.csv"
N_TOTAL = 200
N_BASELINE = 40  # shading_depth_ft == 0 (10 per orientation)


def latin_hypercube_unit(n: int, d: int, rng: random.Random) -> list[list[float]]:
    """n points in [0, 1)^d with one-dimensional stratification (LHS)."""
    out = [[0.0] * d for _ in range(n)]
    for j in range(d):
        perm = list(range(n))
        rng.shuffle(perm)
        for i in range(n):
            out[i][j] = (perm[i] + rng.random()) / n
    return out


def _u_to_index(u: float, n_levels: int) -> int:
    j = int(math.floor(u * n_levels))
    return min(max(j, 0), n_levels - 1)


def _config_dict(
    orientation: str,
    unit_depth: int,
    wwr: float,
    shading_depth: int,
    ceiling_refl: float,
) -> dict:
    return {
        "orientation": orientation,
        "unit_depth_ft": unit_depth,
        "wwr": wwr,
        "shading_depth_ft": shading_depth,
        "shelf_z_ft": SHELF_HEIGHT_FT,
        "ceiling_reflectance": ceiling_refl,
        "internal_surface_refl": WALL_REFL,
        "glazing_product": GLAZING_PRODUCT,
        "glazing_vt": GLAZING_VT,
        "glazing_shgc": GLAZING_SHGC,
        "glazing_U": GLAZING_U,
    }


def build_stratified_lhs(rng: random.Random) -> list[dict]:
    """
    200-run design meeting hard quotas:
    - Exactly 50 rows per orientation (4 x 50).
    - Exactly 40 rows with shading_depth_ft == 0 (10 per orientation).
    - Remaining 160 rows use shading in {1,2,3,4}; per orientation, 4D LHS
      on (unit_depth, wwr, shelf shading index, ceiling).

    Joint 5D LHS cannot enforce both orientation balance and a shading=0
    floor simultaneously; this is stratified / blocked LHS with the same
    seed-driven RNG stream.
    """
    rows: list[dict] = []

    # Phase A: baseline (no shelf), 10 x LHS(3D) per orientation
    for orientation in orientations:
        u = latin_hypercube_unit(10, 3, rng)
        for i in range(10):
            di = _u_to_index(u[i][0], len(unit_depths_ft))
            wi = _u_to_index(u[i][1], len(wwr_levels))
            ci = _u_to_index(u[i][2], len(ceiling_refls))
            rows.append(
                _config_dict(
                    orientation,
                    unit_depths_ft[di],
                    wwr_levels[wi],
                    0,
                    ceiling_refls[ci],
                )
            )

    # Phase B: shelf cases 1–4 ft, 40 x LHS(4D) per orientation
    for orientation in orientations:
        u = latin_hypercube_unit(40, 4, rng)
        for i in range(40):
            di = _u_to_index(u[i][0], len(unit_depths_ft))
            wi = _u_to_index(u[i][1], len(wwr_levels))
            si = _u_to_index(u[i][2], len(shading_depths_shelf))
            ci = _u_to_index(u[i][3], len(ceiling_refls))
            rows.append(
                _config_dict(
                    orientation,
                    unit_depths_ft[di],
                    wwr_levels[wi],
                    shading_depths_shelf[si],
                    ceiling_refls[ci],
                )
            )

    assert len(rows) == N_TOTAL
    rng.shuffle(rows)

    for k, row in enumerate(rows):
        row["config_id"] = "LHS{:03d}".format(k + 1)

    return rows


def _print_counts(label: str, values: list, n: int) -> None:
    counts: dict = {}
    for v in values:
        counts[v] = counts.get(v, 0) + 1
    print("\n{}:".format(label))
    for val in sorted(counts.keys(), key=lambda x: (str(type(x)), str(x))):
        c = counts[val]
        print("  {:>15}: {:>3} samples ({:>5.1f}%)".format(val, c, 100.0 * c / n))


def main() -> None:
    rng = random.Random(SEED)
    configs = build_stratified_lhs(rng)

    fieldnames = [
        "config_id",
        "orientation",
        "unit_depth_ft",
        "wwr",
        "shading_depth_ft",
        "shelf_z_ft",
        "ceiling_reflectance",
        "internal_surface_refl",
        "glazing_product",
        "glazing_vt",
        "glazing_shgc",
        "glazing_U",
    ]

    with open(OUTPUT_PATH, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(configs)

    print("Generated {} configurations (stratified LHS, seed={})".format(len(configs), SEED))
    print("Saved to: {}".format(OUTPUT_PATH))

    n0 = sum(1 for c in configs if c["shading_depth_ft"] == 0)
    print("\nBaseline check: shading_depth_ft == 0 -> {} rows (target {})".format(n0, N_BASELINE))

    print("\n" + "=" * 60)
    print("PARAMETER DISTRIBUTION VERIFICATION")
    print("=" * 60)
    n = len(configs)
    _print_counts("Orientation", [c["orientation"] for c in configs], n)
    _print_counts("Unit depth (ft)", [c["unit_depth_ft"] for c in configs], n)
    _print_counts("WWR", [c["wwr"] for c in configs], n)
    _print_counts("Shading depth (ft)", [c["shading_depth_ft"] for c in configs], n)
    _print_counts("Ceiling reflectance", [c["ceiling_reflectance"] for c in configs], n)
    print("\nGlazing (fixed): {} / VT={} SHGC={} U={}".format(
        GLAZING_PRODUCT, GLAZING_VT, GLAZING_SHGC, GLAZING_U,
    ))
    print("=" * 60)


if __name__ == "__main__":
    main()
