#!/usr/bin/env python3
"""
Build standalone `parallel-matrix-dashboard.html`: parallel coordinates + fixed photo matrix.

Does not modify lhs200-filter-board.html or _build_lhs200_html.py. Serve the repo folder
(static HTTP) so relative image paths (e.g. V10 fixes/*.jpg) resolve.
"""

from __future__ import annotations

import base64
import csv
import json
import math
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent
PARALLEL_TAB = ROOT / "_parallel_coords_tab.html"
OUT_HTML = ROOT / "parallel-matrix-dashboard.html"

DATA_CANDIDATES = [
    ROOT / "simulation_matrix_FF192.csv",
    ROOT / "simulation_matrix_FF192 - Copy.csv",
    ROOT / "simulation_matrix_LHS200.csv",
]
IMG_DIR = ROOT / "V10 fixes"
ASE_NEW_FROM_PDF = [
    18.6, 9.6, 19.3, 22.5, 9.2, 16.5, 7.6, 0.1, 14.4, 29.3, 11.5, 0.3, 8.1, 10.4, 39.8, 15.5,
    26.5, 22.4, 0.3, 13.0, 12.5, 15.8, 0.3, 31.9, 0.2, 18.3, 15.9, 11.4, 12.0, 16.5, 19.6, 0.3,
]


def pick_csv() -> pathlib.Path:
    for p in DATA_CANDIDATES:
        if p.is_file():
            return p
    raise FileNotFoundError("No simulation CSV found. Tried: " + ", ".join(str(p.name) for p in DATA_CANDIDATES))


def get_ci(row: dict, *names: str):
    for name in names:
        if name in row and row[name] not in (None, ""):
            return row[name]
        ln = name.lower()
        for k, v in row.items():
            if k and str(k).strip().lower() == ln and v not in (None, ""):
                return v
    return ""


def strip_val(v):
    if isinstance(v, str):
        return v.strip()
    return v


def resolve_image_src(image_id: int | None) -> str | None:
    if image_id is None or not IMG_DIR.is_dir():
        return None
    iid = int(image_id)
    for c in (f"{iid}.jpg", f"{iid}.jpeg", f"{iid}.png", f"{iid}(1).jpg", f"{iid}(1).jpeg"):
        p = IMG_DIR / c
        if p.is_file():
            return (pathlib.Path("V10 fixes") / c).as_posix()
    return None


def load_rows() -> tuple[list[dict], pathlib.Path]:
    path = pick_csv()
    rows: list[dict] = []
    with path.open(newline="", encoding="utf-8-sig") as f:
        for i, raw in enumerate(csv.DictReader(f)):
            r = {k: strip_val(v) for k, v in raw.items() if k}
            img_cell = get_ci(r, "Image_id", "image_id")
            if img_cell in ("", None):
                image_id = i
            else:
                try:
                    image_id = int(float(str(img_cell).strip()))
                except ValueError:
                    image_id = i
            rows.append(
                {
                    "config_id": get_ci(r, "config_id"),
                    "orientation": get_ci(r, "orientation"),
                    "unit_depth_ft": get_ci(r, "unit_depth_ft"),
                    "shading_depth_ft": get_ci(r, "shading_depth_ft"),
                    "shelf_z_ft": get_ci(r, "shelf_z_ft"),
                    "ceiling_reflectance": get_ci(r, "ceiling_reflectance"),
                    "internal_surface_refl": get_ci(r, "internal_surface_refl"),
                    "glazing_product": get_ci(r, "glazing_product"),
                    "glazing_vt": get_ci(r, "glazing_vt"),
                    "glazing_shgc": get_ci(r, "glazing_shgc"),
                    "glazing_U": get_ci(r, "glazing_U"),
                    "sda_percent": get_ci(r, "sDA", "sda_percent"),
                    "ase_new": get_ci(r, "ASE", "ase_new", "ase_percent"),
                    "ase_percent": get_ci(r, "ase_percent"),
                    "image_id": image_id,
                }
            )

    if path.name.startswith("simulation_matrix_LHS200"):
        for idx, r in enumerate(rows):
            v = r.get("ase_new")
            if v in ("", None) and idx < len(ASE_NEW_FROM_PDF):
                r["ase_new"] = ASE_NEW_FROM_PDF[idx]

    float_keys = (
        "shading_depth_ft",
        "shelf_z_ft",
        "glazing_vt",
        "glazing_shgc",
        "ceiling_reflectance",
        "internal_surface_refl",
        "sda_percent",
        "ase_percent",
        "ase_new",
        "glazing_U",
    )
    for r in rows:
        for k in float_keys:
            v = r.get(k, "")
            if v in ("", None):
                r[k] = None
            else:
                try:
                    r[k] = float(v)
                except (TypeError, ValueError):
                    r[k] = None
        v = r.get("unit_depth_ft", "")
        if v in ("", None):
            r["unit_depth_ft"] = None
        else:
            try:
                r["unit_depth_ft"] = int(float(v))
            except (TypeError, ValueError):
                r["unit_depth_ft"] = None
        try:
            r["image_id"] = int(r["image_id"])
        except (TypeError, ValueError):
            r["image_id"] = None
        r["image_src"] = resolve_image_src(r.get("image_id"))
    return rows, path


def _pc_floats(rows: list[dict], key: str) -> list[float]:
    xs: list[float] = []
    for r in rows:
        v = r.get(key)
        if v in (None, ""):
            continue
        try:
            xs.append(float(v))
        except (TypeError, ValueError):
            pass
    return xs


def _pc_domain(rows: list[dict], key: str, pad: float = 0.02) -> tuple[float, float]:
    xs = _pc_floats(rows, key)
    if not xs:
        return (0.0, 1.0)
    lo, hi = min(xs), max(xs)
    if abs(hi - lo) < 1e-9:
        return (lo - 0.5, hi + 0.5)
    d = (hi - lo) * pad
    return (lo - d, hi + d)


def _pc_lin_ticks(lo: float, hi: float, n: int = 5) -> list[float]:
    if n < 2:
        return [lo, hi]
    return [lo + (hi - lo) * i / (n - 1) for i in range(n)]


def _pc_smart_ticks(rows: list[dict], key: str, domain: tuple[float, float]) -> list[float]:
    xs = sorted(set(_pc_floats(rows, key)))
    if 1 < len(xs) <= 10:
        return xs
    lo, hi = domain
    return _pc_lin_ticks(lo, hi, 5)


def _pc_numeric_varies(rows: list[dict], key: str) -> bool:
    xs = _pc_floats(rows, key)
    if len(xs) < 2:
        return False
    return (max(xs) - min(xs)) > 1e-9


def build_parallel_axis_defs(rows: list[dict]) -> list[dict]:
    ors = sorted({str(r["orientation"]) for r in rows if r.get("orientation") not in (None, "")})
    prods = sorted({str(r["glazing_product"]) for r in rows if r.get("glazing_product") not in (None, "")})
    if not ors:
        ors = ["—"]
    if not prods:
        prods = ["—"]
    ud = _pc_domain(rows, "unit_depth_ft")
    sh = _pc_domain(rows, "shading_depth_ft")
    sz = _pc_domain(rows, "shelf_z_ft")
    vt = _pc_domain(rows, "glazing_vt")
    shg = _pc_domain(rows, "glazing_shgc")
    cr = _pc_domain(rows, "ceiling_reflectance")
    sda = _pc_domain(rows, "sda_percent")
    ase = _pc_domain(rows, "ase_new")
    return [
        {
            "key": "IN:UnitDepth",
            "label": "Unit depth (ft)",
            "kind": "num",
            "type": "in",
            "domain": list(ud),
            "ticks": [int(round(x)) for x in _pc_smart_ticks(rows, "unit_depth_ft", ud)],
            "fmt": "int",
            "colorMode": "in_depth",
        },
        {
            "key": "IN:Orientation",
            "label": "Orientation",
            "kind": "cat",
            "type": "in",
            "domain": ors,
            "ticks": [],
            "fmt": "id",
            "colorMode": "neutral_cat",
        },
        {
            "key": "IN:ShadingDepthFt",
            "label": "Shading depth (ft)",
            "kind": "num",
            "type": "in",
            "domain": list(sh),
            "ticks": _pc_smart_ticks(rows, "shading_depth_ft", sh),
            "fmt": "float1",
            "colorMode": "in_lerp",
        },
        *(
            [
                {
                    "key": "IN:ShelfZFt",
                    "label": "Shelf z (ft)",
                    "kind": "num",
                    "type": "in",
                    "domain": list(sz),
                    "ticks": _pc_smart_ticks(rows, "shelf_z_ft", sz),
                    "fmt": "float1",
                    "colorMode": "in_lerp",
                }
            ]
            if _pc_numeric_varies(rows, "shelf_z_ft")
            else []
        ),
        {
            "key": "IN:GlazingVT",
            "label": "Glazing VT",
            "kind": "num",
            "type": "in",
            "domain": list(vt),
            "ticks": _pc_lin_ticks(vt[0], vt[1], 4),
            "fmt": "float2",
            "colorMode": "in_lerp",
        },
        {
            "key": "IN:GlazingSHGC",
            "label": "SHGC",
            "kind": "num",
            "type": "in",
            "domain": list(shg),
            "ticks": _pc_lin_ticks(shg[0], shg[1], 4),
            "fmt": "float2",
            "colorMode": "in_lerp",
        },
        {
            "key": "IN:CeilingReflectance",
            "label": "Ceiling refl.",
            "kind": "num",
            "type": "in",
            "domain": list(cr),
            "ticks": _pc_smart_ticks(rows, "ceiling_reflectance", cr),
            "fmt": "float2",
            "colorMode": "in_lerp",
        },
        {
            "key": "IN:GlazingProduct",
            "label": "Glazing product",
            "kind": "cat",
            "type": "in",
            "domain": prods,
            "ticks": [],
            "fmt": "id",
            "colorMode": "neutral_cat",
        },
        {
            "key": "OUT:sDA",
            "label": "sDA",
            "kind": "num",
            "type": "out",
            "domain": list(sda),
            "ticks": _pc_lin_ticks(sda[0], sda[1], 5),
            "fmt": "pct",
            "colorMode": "out_high_good",
            "threshold": 55,
            "thresholdLabel": "55% LEED",
        },
        {
            "key": "OUT:ASE",
            "label": "ASE",
            "kind": "num",
            "type": "out",
            "domain": list(ase),
            "ticks": _pc_lin_ticks(ase[0], ase[1], 5),
            "fmt": "float1",
            "colorMode": "out_low_good",
            "threshold": 20,
            "thresholdLabel": "20% LEED",
        },
    ]


def parallel_row_dicts(rows: list[dict]) -> tuple[list[str], list[dict[str, object]]]:
    include_shelf_z = _pc_numeric_varies(rows, "shelf_z_ft")
    fields = [
        "config_id",
        "IN:UnitDepth",
        "IN:Orientation",
        "IN:ShadingDepthFt",
        *(["IN:ShelfZFt"] if include_shelf_z else []),
        "IN:GlazingVT",
        "IN:GlazingSHGC",
        "IN:CeilingReflectance",
        "IN:GlazingProduct",
        "OUT:sDA",
        "OUT:ASE",
        "image_src",
    ]
    out: list[dict[str, object]] = []
    for r in rows:
        ase = r.get("ase_new")
        if ase in (None, ""):
            ase = r.get("ase_percent")
        row_out: dict[str, object] = {
            "config_id": r.get("config_id") or "",
            "IN:UnitDepth": r.get("unit_depth_ft") if r.get("unit_depth_ft") is not None else "",
            "IN:Orientation": r.get("orientation") or "",
            "IN:ShadingDepthFt": r.get("shading_depth_ft") if r.get("shading_depth_ft") is not None else "",
            "IN:GlazingVT": r.get("glazing_vt") if r.get("glazing_vt") is not None else "",
            "IN:GlazingSHGC": r.get("glazing_shgc") if r.get("glazing_shgc") is not None else "",
            "IN:CeilingReflectance": r.get("ceiling_reflectance")
            if r.get("ceiling_reflectance") is not None
            else "",
            "IN:GlazingProduct": r.get("glazing_product") or "",
            "OUT:sDA": r.get("sda_percent") if r.get("sda_percent") is not None else "",
            "OUT:ASE": ase if ase not in (None, "") else "",
            "image_src": r.get("image_src") or "",
        }
        if include_shelf_z:
            row_out["IN:ShelfZFt"] = r.get("shelf_z_ft") if r.get("shelf_z_ft") is not None else ""
        out.append(row_out)
    return fields, out


def matrix_cols(n: int) -> int:
    if n <= 0:
        return 14
    c = int(math.ceil(math.sqrt(n)))
    return max(12, min(28, c))


def transform_tab_fragment(html: str, cols: int) -> str:
    """Turn tab panel fragment into standalone main content + matrix behavior."""
    html = html.replace(
        '<div id="panel-parallel" class="tab-panel" role="tabpanel" aria-labelledby="tab-parallel-btn">',
        '<main id="parallel-matrix-app" class="parallel-matrix-page">',
        1,
    )
    top_brushed = """  <div class="pc-results-card">
    <div class="pc-results-head">
      <h3 class="pc-results-title">Top brushed runs</h3>
      <span class="pc-count-pill pc-count-pill--sm" id="pc-results-count">0</span>
    </div>
    <div id="pc-results-list" class="pc-results-list"></div>
  </div>
"""
    if top_brushed not in html:
        raise ValueError("Expected Top brushed runs block missing from _parallel_coords_tab.html")
    html = html.replace(top_brushed, "", 1)
    html = html.replace("</div>\n</div>\n<style", "</div>\n</main>\n<style", 1)
    html = html.replace(
        '<div id="pc-photo-grid" class="pc-photo-grid"></div>',
        f'<div id="pc-photo-grid" class="pc-photo-grid pp-matrix-grid" style="--pp-cols:{cols}"></div>',
        1,
    )
    matrix_css = """
.parallel-matrix-page { max-width: 1920px; margin: 0 auto; padding: 10px 12px 28px; box-sizing: border-box; }
.pp-matrix-grid {
  display: grid !important;
  grid-template-columns: repeat(var(--pp-cols, 16), minmax(0, 1fr));
  gap: 5px;
  margin-top: 0.45rem;
  max-height: none;
}
.pp-matrix-grid .pc-photo-item {
  animation: ppMatrixAlive 3.4s ease-in-out infinite;
  animation-delay: calc(var(--m, 0) * -0.088s);
}
.pp-matrix-grid .pc-photo-cap {
  font-size: 0.5rem;
  line-height: 1.25;
  padding: 0.25rem 0.3rem 0.3rem;
}
@keyframes ppMatrixAlive {
  0%, 100% { opacity: 1; filter: brightness(1); transform: scale(1); }
  35% { opacity: 0.88; filter: brightness(1.09); transform: scale(1.012); }
  68% { opacity: 0.93; filter: brightness(0.97); transform: scale(0.992); }
}
@media (prefers-reduced-motion: reduce) {
  .pp-matrix-grid .pc-photo-item { animation: none !important; }
}
"""
    html = html.replace("</style>", matrix_css + "\n</style>", 1)

    html = html.replace(
        "function reorderPhotoGridFilteredFirst() {\n    const pg = document.getElementById(\"pc-photo-grid\");",
        "function reorderPhotoGridFilteredFirst() {\n    return;\n    const pg = document.getElementById(\"pc-photo-grid\");",
        1,
    )
    html = html.replace(
        "const p = document.getElementById(\"panel-parallel\");\n"
        "      if (p && p.classList.contains(\"active\") && __built) {",
        "const p = document.getElementById(\"parallel-matrix-app\");\n      if (p && __built) {",
        1,
    )
    html = html.replace(
        'return `<div class="pc-photo-item" data-cid="${esc(d.config_id)}" data-row-index="${idx}">${img}',
        'return `<div class="pc-photo-item" data-cid="${esc(d.config_id)}" data-row-index="${idx}" style="--m:${idx}">${img}',
        1,
    )
    html = html.replace(
        "Regenerate with _build_lhs200_html.py.",
        "Regenerate with build_parallel_matrix_dashboard.py.",
        2,
    )
    return html


def wrap_document(inner: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Parallel coordinates · simulation matrix</title>
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=DM+Mono:ital,wght@0,300;0,400;0,500;1,300&amp;family=Instrument+Sans:ital,wght@0,300;0,400;0,500;1,400&amp;family=Syne:wght@700;800&amp;display=swap" rel="stylesheet" />
<script src="https://d3js.org/d3.v7.min.js"></script>
<style>
html {{ -webkit-font-smoothing: antialiased; }}
body {{
  margin: 0;
  background: #e8e6e1;
  color: #1c1814;
  font-family: "Instrument Sans", system-ui, sans-serif;
}}
.parallel-matrix-header {{
  padding: 14px 16px 10px;
  border-bottom: 1px solid #d0c9bc;
  background: #f4f1eb;
}}
.parallel-matrix-header h1 {{
  margin: 0;
  font-family: "Syne", sans-serif;
  font-weight: 800;
  font-size: 1.15rem;
  letter-spacing: -0.02em;
}}
.parallel-matrix-header p {{
  margin: 0.35rem 0 0;
  font-size: 0.82rem;
  color: #6b6055;
  max-width: 52rem;
}}
</style>
</head>
<body>
<header class="parallel-matrix-header">
  <h1>Simulation matrix</h1>
  <p>Parallel coordinates (same as main board) plus a fixed grid of renders in run order. Cells use a light staggered pulse so the wall reads a bit like a live matrix display. Deploy this file alone with <code>V10 fixes/</code> and the same CSV source used at build time; data is embedded in the page.</p>
</header>
{inner}
<script>
(function bootParallelMatrix() {{
  if (typeof window.__ensureParallelCoords === "function") {{
    window.__ensureParallelCoords();
  }}
}})();
</script>
</body>
</html>
"""


def main() -> None:
    if not PARALLEL_TAB.is_file():
        raise SystemExit(f"Missing template fragment: {PARALLEL_TAB}")
    rows, data_path = load_rows()
    axis_json = json.dumps(build_parallel_axis_defs(rows), separators=(",", ":"))
    _, dicts = parallel_row_dicts(rows)
    b64 = base64.standard_b64encode(
        json.dumps(dicts, separators=(",", ":")).encode("utf-8")
    ).decode("ascii")
    n = len(dicts)
    cols = matrix_cols(n)

    frag = PARALLEL_TAB.read_text(encoding="utf-8")
    frag = frag.replace("__AXIS_CONFIG__", axis_json).replace("__PC_EMBED_B64__", b64)
    frag = transform_tab_fragment(frag, cols)
    doc = wrap_document(frag)
    OUT_HTML.write_text(doc, encoding="utf-8")
    print(f"Wrote {OUT_HTML} ({len(doc)} bytes) | {n} runs | matrix columns={cols} | data: {data_path.name}")


if __name__ == "__main__":
    main()
