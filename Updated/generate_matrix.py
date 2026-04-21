import csv
import math
import random

# --- Latin Hypercube sample size (edit as needed) ---
N_SAMPLES = 100
SEED = 42

orientations = [0, 90, 180, 270, "center"]
unit_depths = [25, 35, 45, 55]
light_shelf_depths = [0, 1, 2, 3]
ceiling_refls = [0.70, 0.85]

glazing_products = [
    {"name": "Solarban_60", "VT": 0.70, "SHGC": 0.38, "U": 1.70},
    {"name": "Solarban_70XL", "VT": 0.64, "SHGC": 0.27, "U": 1.63},
    {"name": "Solarban_90", "VT": 0.51, "SHGC": 0.23, "U": 1.52},
    {"name": "Solarban_R100", "VT": 0.37, "SHGC": 0.19, "U": 1.48},
    {"name": "Vitro_Acuity", "VT": 0.30, "SHGC": 0.17, "U": 1.45},
]


def latin_hypercube_unit(n: int, d: int, rng: random.Random) -> list[list[float]]:
    """n points in [0, 1)^d with one-dimensional stratification (LHS)."""
    out = [[0.0] * d for _ in range(n)]
    for j in range(d):
        perm = list(range(n))
        rng.shuffle(perm)
        for i in range(n):
            out[i][j] = (perm[i] + rng.random()) / n
    return out


def u_to_index(u: float, n_levels: int) -> int:
    j = int(math.floor(u * n_levels))
    return min(max(j, 0), n_levels - 1)


def sample_lhs(n: int, seed: int) -> list[dict]:
    d = 5  # orientation, depth, shelf, ceiling, glazing
    rng = random.Random(seed)
    u = latin_hypercube_unit(n, d, rng)

    rows = []
    for i in range(n):
        oi = u_to_index(u[i][0], len(orientations))
        di = u_to_index(u[i][1], len(unit_depths))
        si = u_to_index(u[i][2], len(light_shelf_depths))
        ci = u_to_index(u[i][3], len(ceiling_refls))
        gi = u_to_index(u[i][4], len(glazing_products))

        orientation = orientations[oi]
        depth = unit_depths[di]
        shelf = light_shelf_depths[si]
        ceiling = ceiling_refls[ci]
        glazing = glazing_products[gi]

        rows.append(
            {
                "config_id": i + 1,
                "orientation": orientation,
                "unit_depth": depth,
                "light_shelf_depth": shelf,
                "ceiling_refl": ceiling,
                "glazing_product": glazing["name"],
                "glazing_VT": glazing["VT"],
                "glazing_SHGC": glazing["SHGC"],
                "glazing_U": glazing["U"],
            }
        )
    return rows


rows = sample_lhs(N_SAMPLES, SEED)

out_path = "simulation_matrix_lhs.csv"
fieldnames = [
    "config_id",
    "orientation",
    "unit_depth",
    "light_shelf_depth",
    "ceiling_refl",
    "glazing_product",
    "glazing_VT",
    "glazing_SHGC",
    "glazing_U",
]

with open(out_path, "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)

print("LHS: {} samples, {} dimensions, seed={}".format(len(rows), 5, SEED))
print("Saved to {}".format(out_path))
