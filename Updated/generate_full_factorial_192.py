import csv

# Full factorial: 4×4×3×2×2 = 192
unit_depths_ft = [35, 45, 55, 60]
orientations = ["N", "S", "E", "W"]
shading_depth_ft_levels = [0, 1, 2]
ceiling_refls = [0.70, 0.85]
glazing_vts = [0.64, 0.70]

# Same fixed fields as simulation_matrix_LHS200_v2 (wwr held constant — not in this factorial)
WWR_FIXED = 0.40
SHELF_Z_FT = 7.0
INTERNAL_SURFACE_REFL = 0.50
GLAZING_PRODUCT = "Solarban_72"
# VT is factorial; SHGC/U kept fixed for downstream compatibility (adjust if your energy model varies these with VT)
GLAZING_SHGC = 0.24
GLAZING_U = 1.60

OUTPUT = "simulation_matrix_FF192.csv"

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

rows = []
n = 1
for unit_depth_ft in unit_depths_ft:
    for orientation in orientations:
        for shading_depth_ft in shading_depth_ft_levels:
            for ceiling_reflectance in ceiling_refls:
                for glazing_vt in glazing_vts:
                    rows.append(
                        {
                            "config_id": "FF{:03d}".format(n),
                            "orientation": orientation,
                            "unit_depth_ft": unit_depth_ft,
                            "wwr": WWR_FIXED,
                            "shading_depth_ft": shading_depth_ft,
                            "shelf_z_ft": SHELF_Z_FT,
                            "ceiling_reflectance": ceiling_reflectance,
                            "internal_surface_refl": INTERNAL_SURFACE_REFL,
                            "glazing_product": GLAZING_PRODUCT,
                            "glazing_vt": glazing_vt,
                            "glazing_shgc": GLAZING_SHGC,
                            "glazing_U": GLAZING_U,
                        }
                    )
                    n += 1

assert len(rows) == 192

with open(OUTPUT, "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)

print("Wrote {} rows to {}".format(len(rows), OUTPUT))
