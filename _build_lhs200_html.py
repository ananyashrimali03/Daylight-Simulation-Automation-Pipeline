import base64
import csv
import json
import pathlib

PARALLEL_TAB_PATH = pathlib.Path(__file__).resolve().parent / "_parallel_coords_tab.html"
PARALLEL_CSV_PATH = pathlib.Path(__file__).resolve().parent / "data.csv"

ROOT = pathlib.Path(__file__).resolve().parent
DATA_CANDIDATES = [
    ROOT / "simulation_matrix_FF192.csv",
    ROOT / "simulation_matrix_FF192 - Copy.csv",
    ROOT / "simulation_matrix_LHS200.csv",
]
IMG_DIR = ROOT / "V10 fixes"
# Legacy LHS200 only: fill ASE when missing (PDF merge).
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


path = pick_csv()
source_filename = path.name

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

FLOAT_KEYS = (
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
    for k in FLOAT_KEYS:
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


def write_parallel_data_csv(rows: list[dict], dest: pathlib.Path) -> None:
    fields, dicts = parallel_row_dicts(rows)
    with dest.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for row_out in dicts:
            w.writerow(row_out)


_parallel_axis_json = json.dumps(build_parallel_axis_defs(rows), separators=(",", ":"))
_, _parallel_pc_dicts = parallel_row_dicts(rows)
_pc_embed_b64 = base64.standard_b64encode(
    json.dumps(_parallel_pc_dicts, separators=(",", ":")).encode("utf-8")
).decode("ascii")
_parallel_tab_html = ""
if PARALLEL_TAB_PATH.is_file():
    _parallel_tab_html = (
        PARALLEL_TAB_PATH.read_text(encoding="utf-8")
        .replace("__AXIS_CONFIG__", _parallel_axis_json)
        .replace("__PC_EMBED_B64__", _pc_embed_b64)
    )
else:
    _parallel_tab_html = '<p class="note">Parallel tab template missing (_parallel_coords_tab.html).</p>'
write_parallel_data_csv(rows, PARALLEL_CSV_PATH)

js = json.dumps(rows, separators=(",", ":"))

html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>LEED Compliance Daylight Design Recommendations</title>
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=DM+Mono:ital,wght@0,300;0,400;0,500;1,300&amp;family=Instrument+Sans:ital,wght@0,300;0,400;0,500;1,400&amp;family=Syne:wght@700;800&amp;display=swap" rel="stylesheet" />
<script src="https://d3js.org/d3.v7.min.js"></script>
<style>
:root {{
  --bg: #f2f2f0;
  --surface: #ffffff;
  --line: #dededc;
  --line-strong: #c8c8c4;
  --text: #141414;
  --muted: #5a5a58;
  --faint: #8c8c88;
  --accent: #141414;
  --mono: ui-monospace, "Cascadia Code", "SFMono-Regular", Menlo, Consolas, monospace;
  --sans: system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
}}
* {{ box-sizing: border-box; }}
html {{ -webkit-font-smoothing: antialiased; }}
body {{
  margin: 0;
  font-family: var(--sans);
  font-size: 15px;
  background: var(--bg);
  color: var(--text);
  line-height: 1.55;
  min-height: 100vh;
  letter-spacing: -0.01em;
}}
header {{
  padding: 2rem 1.75rem 1.5rem;
  border-bottom: 1px solid var(--line);
  background: var(--surface);
}}
header h1 {{
  margin: 0 0 0.5rem;
  font-size: 1.05rem;
  font-weight: 600;
  letter-spacing: 0.02em;
  text-transform: uppercase;
  color: var(--text);
}}
header p {{ margin: 0; color: var(--muted); font-size: 0.8125rem; max-width: 52rem; font-weight: 400; }}
main {{ margin: 0 auto; max-width: 1120px; padding: 0 0 3rem; }}
.app-tabs {{
  display: flex;
  gap: 0.25rem;
  padding: 0 1.75rem;
  border-bottom: 1px solid var(--line);
  background: var(--surface);
}}
.app-tab {{
  font: inherit;
  font-size: 0.68rem;
  font-weight: 500;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  padding: 0.75rem 0.6rem;
  min-width: unset;
  background: transparent;
  border: none;
  border-bottom: 2px solid transparent;
  border-radius: 0;
  color: var(--muted);
  cursor: pointer;
}}
.app-tab:hover {{ color: var(--text); }}
.app-tab.active {{ color: var(--text); border-bottom-color: var(--text); }}
.tab-panel {{ display: none; padding: 1.75rem 1.75rem 0; }}
.tab-panel.active {{ display: block; }}
.analysis-banner {{ margin-bottom: 0.5rem; }}
.analysis-sections {{ display: flex; flex-direction: column; gap: 1.5rem; }}
.chart-panel h2 {{ margin-top: 0; }}
.plot-h {{
  min-height: 320px;
  height: 36vh;
  max-height: 440px;
  width: 100%;
  max-width: 100%;
  min-width: 0;
  overflow: hidden;
  box-sizing: border-box;
}}
.chart-panel {{ max-width: 100%; overflow: hidden; box-sizing: border-box; }}
.plot-pair {{
  display: grid;
  grid-template-columns: 1fr;
  gap: 1rem;
  width: 100%;
  max-width: 100%;
  box-sizing: border-box;
}}
@media (min-width: 720px) {{
  .plot-pair {{ grid-template-columns: 1fr 1fr; align-items: stretch; }}
}}
.plot-pair-col {{ min-width: 0; max-width: 100%; }}
.plot-pair-col .subheading {{ margin-bottom: 0.35rem; }}
.plot-h-half {{
  min-height: 280px;
  height: 34vh;
  max-height: 400px;
  width: 100%;
  min-width: 0;
  overflow: hidden;
  box-sizing: border-box;
}}
.analysis-error {{ color: var(--muted); padding: 1rem 0; }}
.study-summary {{ margin-bottom: 0.25rem; }}
.study-summary > h2 {{ margin-top: 0; }}
.study-grid {{
  display: grid;
  grid-template-columns: 1fr;
  gap: 1.25rem;
  margin-top: 0.75rem;
}}
@media (min-width: 860px) {{
  .study-grid {{ grid-template-columns: 1fr 1fr; align-items: start; }}
}}
.study-table {{
  width: 100%;
  border-collapse: collapse;
  font-size: 0.78rem;
  font-family: var(--mono);
}}
.study-table th, .study-table td {{
  text-align: left;
  padding: 0.4rem 0.5rem;
  border-bottom: 1px solid var(--line);
  vertical-align: top;
}}
.study-table th {{
  color: var(--faint);
  font-weight: 500;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  font-size: 0.62rem;
}}
.study-table td:first-child {{ font-weight: 500; color: var(--text); width: 34%; }}
.study-table td:nth-child(2) {{ color: var(--muted); width: 12%; white-space: nowrap; }}
.study-table td:nth-child(3) {{ color: var(--muted); }}
.study-fixed .study-table td:first-child {{ width: 38%; }}
.study-fixed .study-table td:nth-child(2) {{ width: 18%; }}
.controls {{
  display: flex;
  flex-wrap: wrap;
  gap: 1.25rem;
  align-items: flex-end;
  margin-bottom: 1.75rem;
}}
.field {{ display: flex; flex-direction: column; gap: 0.4rem; }}
.field label {{
  font-size: 0.65rem;
  font-weight: 500;
  text-transform: uppercase;
  letter-spacing: 0.12em;
  color: var(--faint);
}}
select, button {{
  font: inherit;
  padding: 0.5rem 0.75rem;
  border-radius: 2px;
  border: 1px solid var(--line-strong);
  background: var(--surface);
  color: var(--text);
  min-width: 7.5rem;
}}
select {{ font-variant-numeric: tabular-nums; cursor: pointer; }}
button {{
  background: var(--accent);
  border-color: var(--accent);
  color: #fafafa;
  cursor: pointer;
  font-weight: 500;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  font-size: 0.7rem;
}}
button:hover {{ background: #2a2a2a; border-color: #2a2a2a; }}
button:focus, select:focus {{ outline: 1px solid var(--text); outline-offset: 2px; }}
.grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 1.5rem; }}
@media (max-width: 820px) {{ .grid-2 {{ grid-template-columns: 1fr; }} }}
.panel {{
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 2px;
  padding: 1.25rem 1.35rem;
}}
.panel h2 {{
  margin: 0 0 0.65rem;
  font-size: 0.7rem;
  font-weight: 600;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--faint);
}}
.subheading {{
  margin: 0 0 0.5rem;
  font-size: 0.65rem;
  font-weight: 500;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--faint);
}}
dl + .subheading, .metrics + .subheading,
.rec-row + .subheading, .metrics-with-thumb + .subheading {{ margin-top: 1.15rem; }}
.metrics-lead {{ margin: 0 0 0.55rem; font-size: 0.8125rem; color: var(--muted); font-weight: 400; }}
.metrics-lead strong {{ font-weight: 600; color: var(--text); }}
dl {{
  margin: 0;
  display: grid;
  grid-template-columns: minmax(7rem, auto) 1fr;
  gap: 0.4rem 1.25rem;
  font-size: 0.8125rem;
}}
dt {{
  color: var(--faint);
  font-family: var(--mono);
  font-size: 0.7rem;
  font-weight: 500;
  letter-spacing: 0.04em;
}}
dd {{ margin: 0; font-variant-numeric: tabular-nums; font-family: var(--mono); font-size: 0.8125rem; }}
.metrics {{ display: flex; gap: 1rem; flex-wrap: wrap; }}
.metric {{
  background: var(--bg);
  border-radius: 2px;
  padding: 0.75rem 1rem;
  min-width: 6.5rem;
  border: 1px solid var(--line);
}}
.metric .v {{
  font-size: 1.35rem;
  font-weight: 500;
  font-variant-numeric: tabular-nums;
  font-family: var(--mono);
  letter-spacing: -0.02em;
}}
.metric .l {{
  font-size: 0.6rem;
  color: var(--faint);
  text-transform: uppercase;
  letter-spacing: 0.12em;
  font-weight: 500;
}}
.note {{ font-size: 0.75rem; color: var(--muted); margin-top: 0.85rem; line-height: 1.5; }}
code {{
  font-family: var(--mono);
  font-size: 0.78em;
  background: var(--bg);
  border: 1px solid var(--line);
  padding: 0.12em 0.35em;
  border-radius: 2px;
}}
table {{ width: 100%; border-collapse: collapse; font-size: 0.75rem; font-family: var(--mono); }}
th, td {{ text-align: left; padding: 0.5rem 0.55rem; border-bottom: 1px solid var(--line); }}
th {{
  color: var(--faint);
  font-weight: 500;
  position: sticky;
  top: 0;
  background: var(--surface);
  text-transform: uppercase;
  letter-spacing: 0.08em;
  font-size: 0.65rem;
  border-bottom-color: var(--line-strong);
}}
tr:hover td {{ background: #f7f7f5; }}
tr.optimal td {{
  background: #ebeae6;
  box-shadow: inset 3px 0 0 0 var(--text);
}}
.wrap-table {{
  max-height: 320px;
  overflow: auto;
  border: 1px solid var(--line);
  border-radius: 2px;
  margin-top: 0.6rem;
  background: var(--surface);
}}
.empty {{ color: var(--muted); padding: 0.5rem 0; font-size: 0.875rem; }}
kbd {{
  font-family: var(--mono);
  font-size: 0.8em;
  background: var(--bg);
  padding: 0.15em 0.4em;
  border-radius: 2px;
  border: 1px solid var(--line-strong);
}}
.rec-row {{
  display: grid;
  grid-template-columns: clamp(88px, 18vw, 132px) minmax(0, 1fr);
  gap: 1rem;
  align-items: start;
  margin-bottom: 0.35rem;
}}
.dl-block {{ margin: 0; }}
.metrics-with-thumb {{
  display: flex;
  align-items: flex-start;
  gap: 1rem;
  flex-wrap: wrap;
}}
.sim-thumb {{
  display: block;
  width: 100%;
  max-width: 132px;
  height: auto;
  aspect-ratio: 4 / 3;
  object-fit: cover;
  border: 1px solid var(--line);
  border-radius: 2px;
  background: var(--bg);
}}
.sim-thumb-ph {{
  width: 100%;
  max-width: 132px;
  aspect-ratio: 4 / 3;
  border: 1px dashed var(--line-strong);
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--faint);
  font-family: var(--mono);
  font-size: 0.75rem;
  border-radius: 2px;
  background: var(--bg);
}}
.sim-thumb-table {{
  display: block;
  width: 88px;
  max-height: 66px;
  object-fit: cover;
  border: 1px solid var(--line);
  border-radius: 2px;
  background: var(--bg);
}}
.td-thumb {{ width: 96px; vertical-align: top; padding: 0.4rem 0.45rem !important; }}
.td-thumb-ph {{
  display: flex;
  align-items: center;
  justify-content: center;
  width: 88px;
  height: 52px;
  font-size: 0.7rem;
  color: var(--faint);
  border: 1px dashed var(--line);
  border-radius: 2px;
}}
</style>
</head>
<body>
<header>
<h1>LEED Compliance Daylight Design Recommendations</h1>
<p>Source: <code>{source_filename}</code>. Metrics use sDA and ASE from the matrix (rendered as sDA% and ASE% in the UI). Each row’s <code>Image_id</code> matches the render file name in <code>V10 fixes/</code> (simulation index starting at 0); missing IDs use row order. Choose unit depth and orientation, then press <kbd>Enter</kbd> or click Apply.</p>
</header>
<main>
<nav class="app-tabs" role="tablist" aria-label="Sections">
<button type="button" class="app-tab active" role="tab" aria-selected="true" data-tab="explore" id="tab-explore">Explore</button>
<button type="button" class="app-tab" role="tab" aria-selected="false" data-tab="analysis" id="tab-analysis-btn">Analysis</button>
<button type="button" class="app-tab" role="tab" aria-selected="false" data-tab="parallel" id="tab-parallel-btn">Parallel coordinates</button>
</nav>
<div id="panel-explore" class="tab-panel active" role="tabpanel" aria-labelledby="tab-explore">
<section class="controls">
<div class="field"><label for="depth">Unit depth (ft)</label><select id="depth"></select></div>
<div class="field"><label for="orient">Orientation</label><select id="orient"></select></div>
<button type="button" id="apply">Apply filter</button>
</section>
<div class="grid-2">
<div class="panel">
<h2>Recommended design (balanced pick)</h2>
<p class="note">Among rows with both sDA and ASE: <strong>Daylight-first</strong> maximizes sDA% then minimizes ASE on ties. <strong>Glare-first</strong> minimizes ASE then maximizes sDA% on ties. If they disagree, both are shown.</p>
<div id="rec-design"></div>
</div>
<div class="panel">
<h2>Daylight metrics for selection</h2>
<div id="rec-metrics"></div>
</div>
</div>
<div class="panel" style="margin-top:1.25rem">
<h2>All matching simulation runs</h2>
<div id="all-table"></div>
</div>
</div>
<div id="panel-analysis" class="tab-panel" role="tabpanel" aria-labelledby="tab-analysis-btn">
<section class="panel analysis-banner">
<h2>Parameter & performance analysis</h2>
<p class="note" id="analysis-note">Interactive charts over the full matrix. Discrete inputs use <strong>categorical axes</strong> so unused intermediate levels do not appear. <strong>Pareto</strong> highlights non-dominated runs (higher sDA, lower ASE). <strong>Illustrative LEED</strong> uses sDA ≥ 55% and ASE ≤ 20% as a coarse screen only.</p>
</section>
<section class="panel study-summary" aria-label="Parametric study definition">
<h2>Parametric study — variable levels</h2>
<div class="study-grid">
<table class="study-table">
<thead><tr><th>Parameter</th><th>Levels</th><th>Values</th></tr></thead>
<tbody>
<tr><td>Orientation</td><td>4</td><td>N, S, E, W</td></tr>
<tr><td>Unit depth</td><td>3</td><td>35 ft, 45 ft, 55 ft</td></tr>
<tr><td>Light shelf depth (shading)</td><td>3</td><td>0 ft, 1 ft, 2 ft</td></tr>
<tr><td>Glazing product</td><td>2</td><td>Solarban 70 (VT=0.64), Solarban 72 (VT=0.70)</td></tr>
<tr><td>Ceiling reflectance</td><td>2</td><td>0.70, 0.85</td></tr>
</tbody>
</table>
<div class="study-fixed">
<h3 class="subheading">Fixed parameters</h3>
<table class="study-table">
<tbody>
<tr><td>Room width</td><td>20 ft</td><td>Gulf Tower bay width</td></tr>
<tr><td>Ceiling height</td><td>10 ft</td><td>Gulf Tower floor-to-floor</td></tr>
<tr><td>Window head</td><td>9 ft</td><td>Existing façade</td></tr>
<tr><td>Window sill</td><td>2.5 ft</td><td>Existing façade</td></tr>
<tr><td>WWR</td><td>55.2%</td><td>Existing curtain wall</td></tr>
<tr><td>Shelf height (shelf z)</td><td>7.0 ft</td><td>Optimal (≈ 2/3 window height)</td></tr>
<tr><td>Wall reflectance</td><td>0.50</td><td>Standard residential finish</td></tr>
<tr><td>Weather file</td><td>Pittsburgh EPW</td><td>Site-specific</td></tr>
<tr><td>Grid size</td><td>0.5 m</td><td>LEED v4</td></tr>
<tr><td>Grid offset</td><td>0.8 m</td><td>LEED v4</td></tr>
<tr><td>sDA threshold</td><td>300 lux / 50%</td><td>LEED v4</td></tr>
<tr><td>ASE threshold</td><td>1000 lux / 250 h</td><td>LEED v4</td></tr>
</tbody>
</table>
</div>
</div>
<p class="note"><strong>Total simulations:</strong> 216 — FF192: 4 orientations × 3 shelf depths × 2 glazing × 2 ceiling = 192 (35 ft); GT024: E/W × 3 × 2 × 2 = 24 (55 ft); plus 4 targeted 55 ft validation runs and 24 runs at 45 ft E/W.</p>
</section>
<div class="analysis-sections">
<section class="panel chart-panel"><h2>sDA & ASE by façade orientation</h2><div id="ch-box-ori" class="plot-h"></div></section>
<section class="panel chart-panel"><h2>sDA by glazing product</h2><div id="ch-box-product" class="plot-h"></div></section>
<section class="panel chart-panel"><h2>Pareto: sDA vs ASE</h2><div id="ch-pareto" class="plot-h"></div></section>
<section class="panel chart-panel">
<h2>Ceiling reflectance (simulated levels only)</h2>
<p class="note" style="margin-top:0.25rem">Fixed shelf height is not plotted. Two panels: sDA and ASE.</p>
<div class="plot-pair">
<div class="plot-pair-col"><h3 class="subheading">sDA (%)</h3><div id="ch-refl-sda" class="plot-h-half"></div></div>
<div class="plot-pair-col"><h3 class="subheading">ASE (%)</h3><div id="ch-refl-ase" class="plot-h-half"></div></div>
</div>
</section>
<section class="panel chart-panel">
<h2>Shading depth — all runs (simulated levels only)</h2>
<div class="plot-pair">
<div class="plot-pair-col"><h3 class="subheading">sDA (%)</h3><div id="ch-shade-sda-sc" class="plot-h-half"></div></div>
<div class="plot-pair-col"><h3 class="subheading">ASE (%)</h3><div id="ch-shade-ase-sc" class="plot-h-half"></div></div>
</div>
</section>
<section class="panel chart-panel">
<h2>Shading depth — means by level</h2>
<div class="plot-pair">
<div class="plot-pair-col"><h3 class="subheading">Mean sDA</h3><div id="ch-shade-mean-sda" class="plot-h-half"></div></div>
<div class="plot-pair-col"><h3 class="subheading">Mean ASE</h3><div id="ch-shade-mean-ase" class="plot-h-half"></div></div>
</div>
</section>
<section class="panel chart-panel">
<h2>Glazing VT (simulated levels; color = orientation)</h2>
<div class="plot-pair">
<div class="plot-pair-col"><h3 class="subheading">sDA (%)</h3><div id="ch-vt-sda" class="plot-h-half"></div></div>
<div class="plot-pair-col"><h3 class="subheading">ASE (%)</h3><div id="ch-vt-ase" class="plot-h-half"></div></div>
</div>
</section>
<section class="panel chart-panel"><h2>Sensitivity to sDA (Pearson r, varying inputs only)</h2><div id="ch-sens" class="plot-h"></div></section>
<section class="panel chart-panel"><h2>Illustrative LEED compliance rate by orientation</h2><div id="ch-leed" class="plot-h"></div></section>
</div>
</div>
{_parallel_tab_html}
</main>
<script src="https://cdn.jsdelivr.net/npm/plotly.js-dist-min@2.35.2/plotly.min.js" charset="utf-8"></script>
<script>
const SIM_ROWS = {js};
function uniqSorted(arr) {{ return [...new Set(arr)].sort((a,b)=>a-b); }}
function uniqSortedDesc(arr) {{ return [...new Set(arr)].sort((a,b)=>b-a); }}
function orientations(rows) {{ return [...new Set(rows.map(r=>r.orientation))].sort(); }}
function hasMetrics(r) {{ return r.sda_percent != null && r.ase_new != null; }}
function pickDaylightFirst(sub) {{
  const ok = sub.filter(hasMetrics);
  if (!ok.length) return null;
  return ok.reduce((best, r) => {{
    if (r.sda_percent > best.sda_percent) return r;
    if (r.sda_percent < best.sda_percent) return best;
    return r.ase_new < best.ase_new ? r : best;
  }});
}}
function pickGlareFirst(sub) {{
  const ok = sub.filter(hasMetrics);
  if (!ok.length) return null;
  return ok.reduce((best, r) => {{
    if (r.ase_new < best.ase_new) return r;
    if (r.ase_new > best.ase_new) return best;
    return r.sda_percent > best.sda_percent ? r : best;
  }});
}}
function escAttr(s) {{
  if (s == null) return '';
  return String(s).replace(/&/g,'&amp;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');
}}
function thumbHtml(r) {{
  const src = r.image_src;
  if (!src) return '<div class="sim-thumb-ph" aria-hidden="true">—</div>';
  const alt = 'Render ' + (r.config_id || r.image_id);
  return '<img class="sim-thumb" src="'+escAttr(src)+'" alt="'+escAttr(alt)+'" loading="lazy" />';
}}
function tableThumb(r) {{
  const src = r.image_src;
  if (!src) return '<span class="td-thumb-ph">—</span>';
  return '<img class="sim-thumb-table" src="'+escAttr(src)+'" alt="" loading="lazy" />';
}}
function dlFromRow(best) {{
  let u = '';
  if (best.glazing_U != null && best.glazing_U !== '') {{
    u = '<dt>Glazing U</dt><dd>' + fmtNum(best.glazing_U, 2) + '</dd>';
  }}
  return '<div class="rec-row">' + thumbHtml(best) + '<dl class="dl-block">' +
    '<dt>Config ID</dt><dd>' + esc(best.config_id) + '</dd>' +
    '<dt>Image id</dt><dd>' + (best.image_id != null ? esc(String(best.image_id)) : '—') + '</dd>' +
    '<dt>Unit depth</dt><dd>' + best.unit_depth_ft + ' ft</dd>' +
    '<dt>Orientation</dt><dd>' + esc(best.orientation) + '</dd>' +
    '<dt>Shading depth</dt><dd>' + fmtNum(best.shading_depth_ft, 1) + ' ft</dd>' +
    '<dt>Shelf height (shelf z)</dt><dd>' + fmtNum(best.shelf_z_ft, 1) + ' ft</dd>' +
    '<dt>Glazing product</dt><dd>' + esc(best.glazing_product) + '</dd>' +
    '<dt>Glazing VT</dt><dd>' + fmtNum(best.glazing_vt, 2) + '</dd>' +
    '<dt>Glazing SHGC</dt><dd>' + fmtNum(best.glazing_shgc, 2) + '</dd>' +
    u +
    '</dl></div>';
}}
function metricsBlock(best) {{
  return '<p class="metrics-lead">For unit depth <strong>' + best.unit_depth_ft + ' ft</strong>, orientation <strong>' + esc(best.orientation) + '</strong>:</p>' +
    '<div class="metrics-with-thumb">' + thumbHtml(best) +
    '<div class="metrics">' +
    '<div class="metric"><div class="l">sDA (%)</div><div class="v">' + fmtNum(best.sda_percent, 2) + '</div></div>' +
    '<div class="metric"><div class="l">ASE (%)</div><div class="v">' + fmtNum(best.ase_new, 2) + '</div></div>' +
    '</div></div>';
}}
function fmtNum(x, d=2) {{ if (x == null || x === '') return '—'; return Number(x).toFixed(d); }}
function esc(s) {{ if (s == null) return ''; const t = String(s); return t.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }}
function render() {{
  const depthSel = document.getElementById('depth');
  const orientSel = document.getElementById('orient');
  const d = Number(depthSel.value);
  const o = orientSel.value;
  const sub = SIM_ROWS.filter(r => r.unit_depth_ft === d && r.orientation === o);
  const bestD = pickDaylightFirst(sub);
  const bestG = pickGlareFirst(sub);
  const recD = document.getElementById('rec-design');
  const recM = document.getElementById('rec-metrics');
  const tbl = document.getElementById('all-table');
  if (!sub.length) {{
    recD.innerHTML = '<p class="empty">No rows match.</p>';
    recM.innerHTML = '';
    tbl.innerHTML = '';
    return;
  }}
  if (bestD) {{
    let designHtml = '<h3 class="subheading">Daylight-first</h3>' + dlFromRow(bestD);
    if (bestG && bestG.config_id !== bestD.config_id) {{
      designHtml += '<h3 class="subheading">Glare-first (lowest ASE, then highest sDA)</h3>' + dlFromRow(bestG);
    }}
    recD.innerHTML = designHtml;
    let mHtml = '<h3 class="subheading">Daylight-first</h3>' + metricsBlock(bestD);
    if (bestG && bestG.config_id !== bestD.config_id) {{
      mHtml += '<h3 class="subheading">Glare-first</h3>' + metricsBlock(bestG);
    }}
    recM.innerHTML = mHtml;
  }} else {{
    recD.innerHTML = '<p class="empty">No sDA / ASE values for this filter yet. See the table for parameters.</p>';
    recM.innerHTML = '<p class="empty">Add sDA and ASE to the spreadsheet to enable recommendations.</p>';
  }}
  const cols = ['render','config_id','image_id','unit_depth_ft','orientation','shading_depth_ft','shelf_z_ft','glazing_product','glazing_vt','glazing_shgc','sda_percent','ase_new'];
  let h = '<div class="wrap-table"><table><thead><tr>' +
    cols.map(c => '<th>' + (c === 'render' ? 'Render' : c) + '</th>').join('') + '</tr></thead><tbody>';
  const mark = (r) => (bestD && r.config_id === bestD.config_id) || (bestG && r.config_id === bestG.config_id);
  for (const r of sub) {{
    const cls = mark(r) ? ' class="optimal"' : '';
    h += '<tr'+cls+'><td class="td-thumb">' + tableThumb(r) + '</td><td>' + esc(r.config_id) + '</td><td>' + (r.image_id != null ? esc(String(r.image_id)) : '—') + '</td><td>' + esc(r.unit_depth_ft) + '</td><td>' + esc(r.orientation) + '</td><td>' +
      fmtNum(r.shading_depth_ft,1) + '</td><td>' + fmtNum(r.shelf_z_ft,1) + '</td><td>' + esc(r.glazing_product) + '</td><td>' +
      fmtNum(r.glazing_vt,2) + '</td><td>' + fmtNum(r.glazing_shgc,2) + '</td><td>' +
      fmtNum(r.sda_percent,2) + '</td><td>' + fmtNum(r.ase_new,2) + '</td></tr>';
  }}
  h += '</tbody></table></div><p class="note">Left-accent rows are daylight-first and/or glare-first picks (when both agree, one row).</p>';
  tbl.innerHTML = h;
}}
let __analysisBuilt = false;
const __plotlyIds = [];
function mean(a) {{
  if (!a.length) return 0;
  return a.reduce((x,y)=>x+y,0) / a.length;
}}
function pearson(xs, ys) {{
  const n = Math.min(xs.length, ys.length);
  if (n < 4) return 0;
  let sx = 0, sy = 0;
  for (let i = 0; i < n; i++) {{ sx += xs[i]; sy += ys[i]; }}
  sx /= n; sy /= n;
  let num = 0, dx = 0, dy = 0;
  for (let i = 0; i < n; i++) {{
    const vx = xs[i] - sx, vy = ys[i] - sy;
    num += vx * vy; dx += vx * vx; dy += vy * vy;
  }}
  if (!dx || !dy) return 0;
  return num / Math.sqrt(dx * dy);
}}
function paretoPoints(all) {{
  const pts = all.filter(hasMetrics).map(r => ({{ r, sda: r.sda_percent, ase: r.ase_new }}));
  return pts.filter(p => !pts.some(q =>
    q !== p && q.sda >= p.sda && q.ase <= p.ase && (q.sda > p.sda || q.ase < p.ase)
  ));
}}
function layoutBase(t) {{
  return {{
    title: {{ text: t || '', font: {{ size: 11, color: '#5a5a58' }}, pad: 2 }},
    paper_bgcolor: '#ffffff',
    plot_bgcolor: '#fafafa',
    font: {{ family: 'system-ui, Segoe UI, sans-serif', size: 11, color: '#5a5a58' }},
    margin: {{ t: t ? 48 : 32, r: 20, b: 56, l: 58 }},
    showlegend: true,
    legend: {{ orientation: 'h', yanchor: 'bottom', y: 1.02, x: 0, font: {{ size: 10 }} }},
    xaxis: {{ gridcolor: '#e8e8e4', zeroline: false, linecolor: '#dededc' }},
    yaxis: {{ gridcolor: '#e8e8e4', zeroline: false, linecolor: '#dededc' }},
  }};
}}
const PLOT_CFG = {{ responsive: true, displayModeBar: false, displaylogo: false }};
function regPlot(id) {{ __plotlyIds.push(id); }}
function resizePlots() {{
  if (typeof Plotly === 'undefined') return;
  __plotlyIds.forEach(id => {{
    const el = document.getElementById(id);
    if (!el || !el._fullLayout) return;
    try {{ Plotly.Plots.resize(el); }} catch (e) {{}}
  }});
}}
function orientColor(o) {{
  const k = String(o || '').trim().toUpperCase();
  const map = {{ N: '#2563eb', S: '#ea580c', E: '#16a34a', W: '#9333ea', NE: '#0891b2', NW: '#4f46e5', SE: '#ca8a04', SW: '#db2777' }};
  return map[k] || '#0f766e';
}}
/** Unique numeric levels present in data → ordered labels (categorical x-axis). */
function usedDiscreteLabels(rows, key, decimals) {{
  const nums = rows.map(r => r[key]).filter(v => v != null && v !== '').map(Number).filter(x => !isNaN(x));
  const u = [...new Set(nums)].sort((a, b) => a - b);
  const lab = (v) => {{
    const n = Number(v);
    if (decimals != null) return n.toFixed(decimals);
    if (Number.isInteger(n)) return String(n);
    return String(n);
  }};
  const order = u.map(lab);
  const mapVal = (v) => {{
    if (v == null || v === '') return '';
    const n = Number(v);
    const ix = u.indexOf(n);
    return ix >= 0 ? order[ix] : lab(v);
  }};
  return {{ order, mapVal }};
}}
function catXaxis(title, order) {{
  return {{
    type: 'category',
    categoryorder: 'array',
    categoryarray: order,
    title: {{ text: title, standoff: 10 }},
    automargin: true,
    gridcolor: '#e8e8e4',
    zeroline: false
  }};
}}
function rowNumericVaries(rows, key) {{
  const xs = rows.map(r => r[key]).filter(v => v != null && v !== '').map(Number).filter(x => !isNaN(x));
  if (xs.length < 2) return false;
  return (Math.max(...xs) - Math.min(...xs)) > 1e-9;
}}
function layoutHalf(title) {{
  return Object.assign(layoutBase(title), {{
    margin: {{ t: 36, r: 14, b: 48, l: 52 }},
    showlegend: false
  }});
}}
function ensureAnalysis() {{
  if (__analysisBuilt) return;
  const note = document.getElementById('analysis-note');
  if (typeof Plotly === 'undefined') {{
    if (note) note.textContent = 'Charts need the Plotly script (CDN). Check network and reload.';
    __analysisBuilt = true;
    return;
  }}
  const ok = SIM_ROWS.filter(hasMetrics);
  if (!ok.length) {{
    if (note) note.textContent = 'No rows with both sDA and ASE — nothing to chart.';
    __analysisBuilt = true;
    return;
  }}
  const L = (t) => layoutBase(t);
  // Orientation box
  Plotly.newPlot('ch-box-ori', [
    {{ type: 'box', name: 'sDA (%)', y: ok.map(r => r.sda_percent), x: ok.map(r => String(r.orientation)), marker: {{ color: '#2563eb' }} }},
    {{ type: 'box', name: 'ASE (%)', y: ok.map(r => r.ase_new), x: ok.map(r => String(r.orientation)), marker: {{ color: '#ea580c' }} }}
  ], Object.assign(L('Distribution by orientation'), {{
    xaxis: {{ title: 'Orientation' }}, yaxis: {{ title: '%' }}, boxmode: 'group'
  }}), PLOT_CFG);
  regPlot('ch-box-ori');
  // Glazing product
  Plotly.newPlot('ch-box-product', [
    {{ type: 'box', name: 'sDA', y: ok.map(r => r.sda_percent), x: ok.map(r => String(r.glazing_product || '')), marker: {{ color: '#4f46e5' }} }}
  ], Object.assign(L(''), {{
    xaxis: {{ title: 'Glazing product', tickangle: -28 }}, yaxis: {{ title: 'sDA (%)' }}, showlegend: false
  }}), PLOT_CFG);
  regPlot('ch-box-product');
  // Pareto
  const par = paretoPoints(SIM_ROWS);
  const linePts = [...par].sort((a,b) => a.sda - b.sda);
  const lineX = [], lineY = [];
  let best = Infinity;
  for (const p of linePts) {{
    if (p.ase < best) {{ best = p.ase; lineX.push(p.sda); lineY.push(p.ase); }}
  }}
  Plotly.newPlot('ch-pareto', [
    {{ type: 'scatter', mode: 'markers', name: 'All', x: ok.map(r => r.sda_percent), y: ok.map(r => r.ase_new), text: ok.map(r => r.config_id),
      marker: {{ size: 5, color: '#d4d4d0' }},
      hovertemplate: '%{{text}}<br>sDA=%{{x:.2f}}<br>ASE=%{{y:.2f}}<extra></extra>' }},
    {{ type: 'scatter', mode: 'markers', name: 'Pareto', x: par.map(p => p.sda), y: par.map(p => p.ase), text: par.map(p => p.r.config_id),
      marker: {{ size: 9, color: '#141414', symbol: 'diamond' }},
      hovertemplate: '%{{text}}<br>sDA=%{{x:.2f}}<br>ASE=%{{y:.2f}}<extra></extra>' }},
    {{ type: 'scatter', mode: 'lines', name: 'Lower envelope', x: lineX, y: lineY, line: {{ color: '#141414', width: 1, dash: 'dot' }}, showlegend: true, hoverinfo: 'skip' }}
  ], Object.assign(L('Higher sDA and lower ASE are better'), {{
    xaxis: {{ title: 'sDA (%)' }}, yaxis: {{ title: 'ASE (%)' }}
  }}), PLOT_CFG);
  regPlot('ch-pareto');
  // Ceiling reflectance — two panels (discrete x; no fixed shelf z chart)
  const reflD = usedDiscreteLabels(ok, 'ceiling_reflectance', 2);
  const reflX = ok.map(r => reflD.mapVal(r.ceiling_reflectance));
  Plotly.newPlot('ch-refl-sda', [
    {{ type: 'scatter', mode: 'markers', x: reflX, y: ok.map(r => r.sda_percent), text: ok.map(r => r.config_id),
      marker: {{ size: 8, color: '#4f46e5', line: {{ width: 1, color: '#fff' }} }},
      hovertemplate: '%{{text}}<br>Ceiling refl.=%{{x}}<br>sDA=%{{y:.2f}}<extra></extra>' }}
  ], Object.assign(layoutHalf(''), {{
    xaxis: catXaxis('Ceiling reflectance', reflD.order),
    yaxis: {{ title: 'sDA (%)', gridcolor: '#e8e8e4', automargin: true, zeroline: false }}
  }}), PLOT_CFG);
  regPlot('ch-refl-sda');
  Plotly.newPlot('ch-refl-ase', [
    {{ type: 'scatter', mode: 'markers', x: reflX, y: ok.map(r => r.ase_new), text: ok.map(r => r.config_id),
      marker: {{ size: 8, color: '#ea580c', line: {{ width: 1, color: '#fff' }} }},
      hovertemplate: '%{{text}}<br>Ceiling refl.=%{{x}}<br>ASE=%{{y:.2f}}<extra></extra>' }}
  ], Object.assign(layoutHalf(''), {{
    xaxis: catXaxis('Ceiling reflectance', reflD.order),
    yaxis: {{ title: 'ASE (%)', gridcolor: '#e8e8e4', automargin: true, zeroline: false }}
  }}), PLOT_CFG);
  regPlot('ch-refl-ase');
  // Shading depth scatter — two panels
  const shadeD = usedDiscreteLabels(ok, 'shading_depth_ft', null);
  const shadeXord = shadeD.order.map(s => s + ' ft');
  const shadeX = ok.map(r => shadeD.mapVal(r.shading_depth_ft) + ' ft');
  Plotly.newPlot('ch-shade-sda-sc', [
    {{ type: 'scatter', mode: 'markers', x: shadeX, y: ok.map(r => r.sda_percent), text: ok.map(r => r.config_id),
      marker: {{ size: 7, color: '#2563eb', line: {{ width: 1, color: '#fff' }} }},
      hovertemplate: '%{{text}}<br>Shading depth=%{{x}}<br>sDA=%{{y:.2f}}<extra></extra>' }}
  ], Object.assign(layoutHalf(''), {{
    xaxis: catXaxis('Shading depth', shadeXord),
    yaxis: {{ title: 'sDA (%)', gridcolor: '#e8e8e4', automargin: true, zeroline: false }}
  }}), PLOT_CFG);
  regPlot('ch-shade-sda-sc');
  Plotly.newPlot('ch-shade-ase-sc', [
    {{ type: 'scatter', mode: 'markers', x: shadeX, y: ok.map(r => r.ase_new), text: ok.map(r => r.config_id),
      marker: {{ size: 7, color: '#ea580c', line: {{ width: 1, color: '#fff' }} }},
      hovertemplate: '%{{text}}<br>Shading depth=%{{x}}<br>ASE=%{{y:.2f}}<extra></extra>' }}
  ], Object.assign(layoutHalf(''), {{
    xaxis: catXaxis('Shading depth', shadeXord),
    yaxis: {{ title: 'ASE (%)', gridcolor: '#e8e8e4', automargin: true, zeroline: false }}
  }}), PLOT_CFG);
  regPlot('ch-shade-ase-sc');
  // Shading means — two panels
  const shadeMap = new Map();
  for (const r of ok) {{
    const k = r.shading_depth_ft;
    if (k == null) continue;
    if (!shadeMap.has(k)) shadeMap.set(k, {{ sda: [], ase: [] }});
    shadeMap.get(k).sda.push(r.sda_percent);
    shadeMap.get(k).ase.push(r.ase_new);
  }}
  const sx = [...shadeMap.keys()].sort((a,b) => a - b);
  const sxCat = sx.map(v => shadeD.mapVal(v) + ' ft');
  const ysda = sx.map(x => mean(shadeMap.get(x).sda));
  const yase = sx.map(x => mean(shadeMap.get(x).ase));
  Plotly.newPlot('ch-shade-mean-sda', [
    {{ type: 'scatter', mode: 'lines+markers', name: 'Mean sDA', x: sxCat, y: ysda, line: {{ color: '#2563eb', width: 2.5 }}, marker: {{ size: 9, color: '#2563eb' }} }}
  ], Object.assign(layoutHalf(''), {{
    xaxis: catXaxis('Shading depth', sxCat),
    yaxis: {{ title: 'Mean sDA (%)', gridcolor: '#e8e8e4', automargin: true, zeroline: false }}
  }}), PLOT_CFG);
  regPlot('ch-shade-mean-sda');
  Plotly.newPlot('ch-shade-mean-ase', [
    {{ type: 'scatter', mode: 'lines+markers', name: 'Mean ASE', x: sxCat, y: yase, line: {{ color: '#ea580c', width: 2.5 }}, marker: {{ size: 9, color: '#ea580c' }} }}
  ], Object.assign(layoutHalf(''), {{
    xaxis: catXaxis('Shading depth', sxCat),
    yaxis: {{ title: 'Mean ASE (%)', gridcolor: '#e8e8e4', automargin: true, zeroline: false }}
  }}), PLOT_CFG);
  regPlot('ch-shade-mean-ase');
  // Glazing VT — two panels (categorical VT)
  const ors = orientations(SIM_ROWS);
  const vtD = usedDiscreteLabels(ok, 'glazing_vt', 2);
  const tracesVtSda = ors.map((o) => {{
    const sub = ok.filter(r => String(r.orientation) === String(o));
    return {{
      type: 'scatter', mode: 'markers', name: String(o), showlegend: true,
      x: sub.map(r => vtD.mapVal(r.glazing_vt)), y: sub.map(r => r.sda_percent), text: sub.map(r => r.config_id),
      marker: {{ size: 9, color: orientColor(o), line: {{ width: 1, color: '#fff' }}, opacity: 0.9 }},
      hovertemplate: '%{{text}}<br>VT=%{{x}}<br>sDA=%{{y:.2f}}<extra></extra>'
    }};
  }});
  const tracesVtAse = ors.map((o) => {{
    const sub = ok.filter(r => String(r.orientation) === String(o));
    return {{
      type: 'scatter', mode: 'markers', name: String(o), showlegend: false,
      x: sub.map(r => vtD.mapVal(r.glazing_vt)), y: sub.map(r => r.ase_new), text: sub.map(r => r.config_id),
      marker: {{ size: 9, color: orientColor(o), line: {{ width: 1, color: '#fff' }}, opacity: 0.9 }},
      hovertemplate: '%{{text}}<br>VT=%{{x}}<br>ASE=%{{y:.2f}}<extra></extra>'
    }};
  }});
  Plotly.newPlot('ch-vt-sda', tracesVtSda, Object.assign(layoutHalf(''), {{
    xaxis: catXaxis('Glazing VT', vtD.order),
    yaxis: {{ title: 'sDA (%)', gridcolor: '#e8e8e4', automargin: true, zeroline: false }},
    legend: {{ orientation: 'h', yanchor: 'bottom', y: 1.05, x: 0, font: {{ size: 10 }} }}
  }}), PLOT_CFG);
  regPlot('ch-vt-sda');
  Plotly.newPlot('ch-vt-ase', tracesVtAse, Object.assign(layoutHalf(''), {{
    xaxis: catXaxis('Glazing VT', vtD.order),
    yaxis: {{ title: 'ASE (%)', gridcolor: '#e8e8e4', automargin: true, zeroline: false }}
  }}), PLOT_CFG);
  regPlot('ch-vt-ase');
  // Sensitivity — only inputs that actually vary in the matrix (excludes fixed shelf z, etc.)
  const sensKeysAll = [
    ['Shading depth (ft)', 'shading_depth_ft'],
    ['Ceiling refl.', 'ceiling_reflectance'],
    ['Internal refl.', 'internal_surface_refl'],
    ['Glazing VT', 'glazing_vt'],
    ['Glazing SHGC', 'glazing_shgc'],
    ['Unit depth (ft)', 'unit_depth_ft'],
    ['Glazing U', 'glazing_U']
  ];
  const rvals = [];
  const labels = [];
  for (const [lab, key] of sensKeysAll) {{
    if (!rowNumericVaries(ok, key)) continue;
    const xs = [], ys = [];
    for (const r of ok) {{
      const x = r[key];
      if (x == null || r.sda_percent == null) continue;
      xs.push(Number(x)); ys.push(Number(r.sda_percent));
    }}
    if (xs.length >= 4) {{
      labels.push(lab);
      rvals.push(pearson(xs, ys));
    }}
  }}
  if (!labels.length) {{
    document.getElementById('ch-sens').innerHTML = '<p class="note" style="padding:1.5rem 0">No additional varying numeric fields for correlation (fixed inputs omitted).</p>';
  }} else {{
    Plotly.newPlot('ch-sens', [
      {{ type: 'bar', x: rvals, y: labels, orientation: 'h', marker: {{ color: rvals.map(v => v >= 0 ? '#2563eb' : '#c2410c') }} }}
    ], Object.assign(L('Linear correlation with sDA (varying inputs only)'), {{
      xaxis: {{ title: 'Pearson r', range: [-1, 1] }}, yaxis: {{ automargin: true }}, showlegend: false
    }}), PLOT_CFG);
    regPlot('ch-sens');
  }}
  // LEED illustrative
  const SDA_T = 55, ASE_T = 20;
  const byO = new Map();
  for (const o of ors) byO.set(o, {{ ok: 0, tot: 0 }});
  for (const r of ok) {{
    const o = String(r.orientation);
    if (!byO.has(o)) byO.set(o, {{ ok: 0, tot: 0 }});
    const b = byO.get(o);
    b.tot++;
    if (r.sda_percent >= SDA_T && r.ase_new <= ASE_T) b.ok++;
  }}
  const ox = ors, oy = ox.map(o => {{
    const b = byO.get(o);
    return b.tot ? (100 * b.ok / b.tot) : 0;
  }});
  Plotly.newPlot('ch-leed', [
    {{ type: 'bar', x: ox, y: oy, marker: {{ color: '#141414' }}, text: oy.map(v => v.toFixed(1) + '%'), textposition: 'outside' }}
  ], Object.assign(L('Share of runs with sDA ≥ ' + SDA_T + '% and ASE ≤ ' + ASE_T + '%'), {{
    xaxis: {{ title: 'Orientation' }}, yaxis: {{ title: 'Compliant %', range: [0, 105] }}, showlegend: false
  }}), PLOT_CFG);
  regPlot('ch-leed');
  __analysisBuilt = true;
  let rt;
  window.addEventListener('resize', () => {{
    clearTimeout(rt);
    rt = setTimeout(resizePlots, 160);
  }});
}}
function setupTabs() {{
  document.querySelectorAll('.app-tab').forEach(btn => {{
    btn.addEventListener('click', () => {{
      const tab = btn.getAttribute('data-tab');
      document.querySelectorAll('.app-tab').forEach(b => {{
        const on = b === btn;
        b.classList.toggle('active', on);
        b.setAttribute('aria-selected', on ? 'true' : 'false');
      }});
      const pe = document.getElementById('panel-explore');
      const pa = document.getElementById('panel-analysis');
      const pp = document.getElementById('panel-parallel');
      if (pe) pe.classList.toggle('active', tab === 'explore');
      if (pa) pa.classList.toggle('active', tab === 'analysis');
      if (pp) pp.classList.toggle('active', tab === 'parallel');
      if (tab === 'analysis') ensureAnalysis();
      else if (tab === 'parallel' && typeof window.__ensureParallelCoords === 'function') window.__ensureParallelCoords();
      else resizePlots();
    }});
  }});
}}
function init() {{
  const depths = uniqSortedDesc(SIM_ROWS.map(r=>r.unit_depth_ft).filter(x=>x!=null));
  const ors = orientations(SIM_ROWS);
  const depthSel = document.getElementById('depth');
  const orientSel = document.getElementById('orient');
  depthSel.innerHTML = depths.map(d=>'<option value="'+d+'">'+d+' ft</option>').join('');
  orientSel.innerHTML = ors.map(o=>'<option value="'+esc(o)+'">'+esc(o)+'</option>').join('');
  if (depths.length) {{
    depthSel.value = depths.includes(60) ? '60' : (depths.includes(35) ? '35' : String(depths[0]));
  }}
  if (ors.length) orientSel.value = ors[0];
  document.getElementById('apply').addEventListener('click', render);
  document.addEventListener('keydown', e => {{ if (e.key === 'Enter' && (e.target===depthSel || e.target===orientSel)) {{ e.preventDefault(); render(); }}}});
  setupTabs();
  render();
}}
init();
</script>
</body>
</html>
"""

out = ROOT / "lhs200-filter-board.html"
out.write_text(html, encoding="utf-8")
print(
    "Data:",
    path.name,
    "| Wrote",
    out,
    "(" + str(out.stat().st_size) + " bytes)",
    "|",
    PARALLEL_CSV_PATH.name,
    "(" + str(PARALLEL_CSV_PATH.stat().st_size) + " bytes)",
)
