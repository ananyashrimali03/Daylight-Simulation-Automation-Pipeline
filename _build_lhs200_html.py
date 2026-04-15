import csv
import json
import pathlib

path = pathlib.Path(__file__).with_name("simulation_matrix_LHS200.csv")
# From simulation_matrix_LHS200.pdf (page 15), aligned to LHS0001–LHS0032 row order.
ASE_NEW_FROM_PDF = [
    18.6, 9.6, 19.3, 22.5, 9.2, 16.5, 7.6, 0.1, 14.4, 29.3, 11.5, 0.3, 8.1, 10.4, 39.8, 15.5,
    26.5, 22.4, 0.3, 13.0, 12.5, 15.8, 0.3, 31.9, 0.2, 18.3, 15.9, 11.4, 12.0, 16.5, 19.6, 0.3,
]

rows = []
with path.open(newline="", encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        rows.append({k: (v if v is not None else "") for k, v in r.items()})

for i, r in enumerate(rows):
    raw = r.get("ase_new", "")
    if isinstance(raw, str):
        raw = raw.strip()
    if raw in ("", None):
        if i < len(ASE_NEW_FROM_PDF):
            r["ase_new"] = ASE_NEW_FROM_PDF[i]
        else:
            r["ase_new"] = ""

for r in rows:
    for k in [
        "unit_depth_ft",
        "shading_depth_ft",
        "shelf_z_ft",
        "glazing_vt",
        "glazing_shgc",
        "ceiling_reflectance",
        "internal_surface_refl",
        "sda_percent",
        "ase_percent",
        "ase_new",
    ]:
        if k not in r:
            continue
        v = r[k]
        if v == "" or v is None:
            r[k] = None
        else:
            try:
                r[k] = float(v) if k != "unit_depth_ft" else int(float(v))
            except ValueError:
                r[k] = None

js = json.dumps(rows, separators=(",", ":"))

html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>LEED Compliance Daylight Design Recommendations</title>
<style>
:root {{ --bg: #0f1419; --card: #1a2332; --text: #e8eef5; --muted: #8b9bb4; --accent: #3d8bfd; --ok: #2ecc71; --warn: #f39c12; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; font-family: "Segoe UI", system-ui, sans-serif; background: var(--bg); color: var(--text); line-height: 1.5; min-height: 100vh; }}
header {{ padding: 1.25rem 1.5rem; border-bottom: 1px solid #2a3544; }}
header h1 {{ margin: 0 0 0.35rem; font-size: 1.25rem; font-weight: 600; }}
header p {{ margin: 0; color: var(--muted); font-size: 0.875rem; max-width: 56rem; }}
main {{ padding: 1.25rem 1.5rem 2rem; max-width: 1200px; margin: 0 auto; }}
.controls {{ display: flex; flex-wrap: wrap; gap: 1rem; align-items: flex-end; margin-bottom: 1.5rem; }}
.field {{ display: flex; flex-direction: column; gap: 0.35rem; }}
.field label {{ font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); }}
select, button {{ font: inherit; padding: 0.55rem 0.85rem; border-radius: 8px; border: 1px solid #2a3544; background: var(--card); color: var(--text); min-width: 8rem; }}
button {{ background: var(--accent); border-color: #2563c7; color: #fff; cursor: pointer; font-weight: 600; }}
button:hover {{ filter: brightness(1.08); }}
button:focus, select:focus {{ outline: 2px solid var(--accent); outline-offset: 2px; }}
.grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 1.25rem; }}
@media (max-width: 820px) {{ .grid-2 {{ grid-template-columns: 1fr; }} }}
.panel {{ background: var(--card); border: 1px solid #2a3544; border-radius: 12px; padding: 1rem 1.15rem; }}
.panel h2 {{ margin: 0 0 0.75rem; font-size: 0.95rem; font-weight: 600; color: #cbd5e1; }}
dl {{ margin: 0; display: grid; grid-template-columns: auto 1fr; gap: 0.35rem 1rem; font-size: 0.9rem; }}
dt {{ color: var(--muted); }}
dd {{ margin: 0; font-variant-numeric: tabular-nums; }}
.metrics {{ display: flex; gap: 1.25rem; flex-wrap: wrap; }}
.metric {{ background: #0d1117; border-radius: 10px; padding: 0.85rem 1rem; min-width: 7rem; border: 1px solid #2a3544; }}
.metric .v {{ font-size: 1.5rem; font-weight: 700; font-variant-numeric: tabular-nums; }}
.metric .l {{ font-size: 0.7rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; }}
.note {{ font-size: 0.8rem; color: var(--muted); margin-top: 0.75rem; }}
table {{ width: 100%; border-collapse: collapse; font-size: 0.8rem; }}
th, td {{ text-align: left; padding: 0.45rem 0.5rem; border-bottom: 1px solid #2a3544; }}
th {{ color: var(--muted); font-weight: 500; position: sticky; top: 0; background: var(--card); }}
tr:hover td {{ background: rgba(61,139,253,0.06); }}
tr.optimal td {{ background: rgba(46,204,113,0.12); }}
.wrap-table {{ max-height: 320px; overflow: auto; border: 1px solid #2a3544; border-radius: 8px; margin-top: 0.5rem; }}
.empty {{ color: var(--warn); padding: 0.5rem 0; }}
kbd {{ font: inherit; background: #0d1117; padding: 0.1em 0.4em; border-radius: 4px; border: 1px solid #2a3544; }}
</style>
</head>
<body>
<header>
<h1>LEED Compliance Daylight Design Recommendations</h1>
<p>Source: <code>simulation_matrix_LHS200.csv</code>. ASE uses <code>ase_new</code> when present; otherwise the first 32 runs use values from your PDF. Choose unit depth and orientation, then press <kbd>Enter</kbd> or click Apply.</p>
</header>
<main>
<section class="controls">
<div class="field"><label for="depth">Unit depth (ft)</label><select id="depth"></select></div>
<div class="field"><label for="orient">Orientation</label><select id="orient"></select></div>
<button type="button" id="apply">Apply filter</button>
</section>
<div class="grid-2">
<div class="panel">
<h2>Recommended design (balanced pick)</h2>
<p class="note">Among rows with sDA and ASE (<code>ase_new</code>, not <code>ase_percent</code>): <strong>Daylight-first</strong> maximizes sDA% then minimizes ASE on ties. <strong>Glare-first</strong> minimizes ASE then maximizes sDA% on ties. If they disagree, both are shown.</p>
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
</main>
<script>
const LHS200_ROWS = {js};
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
function dlFromRow(best) {{
  return '<dl>' +
    '<dt>Config ID</dt><dd>' + esc(best.config_id) + '</dd>' +
    '<dt>Unit depth</dt><dd>' + best.unit_depth_ft + ' ft</dd>' +
    '<dt>Orientation</dt><dd>' + esc(best.orientation) + '</dd>' +
    '<dt>Shading depth</dt><dd>' + fmtNum(best.shading_depth_ft, 1) + ' ft</dd>' +
    '<dt>Shelf height (shelf z)</dt><dd>' + fmtNum(best.shelf_z_ft, 1) + ' ft</dd>' +
    '<dt>Glazing product</dt><dd>' + esc(best.glazing_product) + '</dd>' +
    '<dt>Glazing VT</dt><dd>' + fmtNum(best.glazing_vt, 2) + '</dd>' +
    '<dt>Glazing SHGC</dt><dd>' + fmtNum(best.glazing_shgc, 2) + '</dd>' +
    '</dl>';
}}
function metricsBlock(best) {{
  return '<p style="margin:0 0 0.5rem;font-size:0.85rem;color:#8b9bb4">For unit depth <strong>' + best.unit_depth_ft + ' ft</strong>, orientation <strong>' + esc(best.orientation) + '</strong>:</p>' +
    '<div class="metrics">' +
    '<div class="metric"><div class="l">sDA (%)</div><div class="v">' + fmtNum(best.sda_percent, 2) + '</div></div>' +
    '<div class="metric"><div class="l">ASE (ase_new)</div><div class="v">' + fmtNum(best.ase_new, 2) + '</div></div>' +
    '</div>';
}}
function fmtNum(x, d=2) {{ if (x == null || x === '') return '—'; return Number(x).toFixed(d); }}
function esc(s) {{ if (s == null) return ''; const t = String(s); return t.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }}
function render() {{
  const depthSel = document.getElementById('depth');
  const orientSel = document.getElementById('orient');
  const d = Number(depthSel.value);
  const o = orientSel.value;
  const sub = LHS200_ROWS.filter(r => r.unit_depth_ft === d && r.orientation === o);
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
    let designHtml = '<h3 style="margin:0 0 0.5rem;font-size:0.85rem;color:#94a3b8">Daylight-first</h3>' + dlFromRow(bestD);
    if (bestG && bestG.config_id !== bestD.config_id) {{
      designHtml += '<h3 style="margin:1rem 0 0.5rem;font-size:0.85rem;color:#94a3b8">Glare-first (lowest ASE, then highest sDA)</h3>' + dlFromRow(bestG);
    }}
    recD.innerHTML = designHtml;
    let mHtml = '<h3 style="margin:0 0 0.5rem;font-size:0.85rem;color:#94a3b8">Daylight-first</h3>' + metricsBlock(bestD);
    if (bestG && bestG.config_id !== bestD.config_id) {{
      mHtml += '<h3 style="margin:1rem 0 0.5rem;font-size:0.85rem;color:#94a3b8">Glare-first</h3>' + metricsBlock(bestG);
    }}
    recM.innerHTML = mHtml;
  }} else {{
    recD.innerHTML = '<p class="empty">No sDA / ase_new values for this filter yet. See the table for input parameters only.</p>';
    recM.innerHTML = '<p class="empty">Add sDA and ase_new to the spreadsheet (or extend the PDF merge list in the build script) to enable the recommendation.</p>';
  }}
  let h = '<div class="wrap-table"><table><thead><tr>' +
    ['config_id','unit_depth_ft','orientation','shading_depth_ft','shelf_z_ft','glazing_product','glazing_vt','glazing_shgc','sda_percent','ase_new']
    .map(c=>'<th>'+c+'</th>').join('') + '</tr></thead><tbody>';
  const mark = (r) => (bestD && r.config_id === bestD.config_id) || (bestG && r.config_id === bestG.config_id);
  for (const r of sub) {{
    const cls = mark(r) ? ' class="optimal"' : '';
    h += '<tr'+cls+'><td>' + esc(r.config_id) + '</td><td>' + esc(r.unit_depth_ft) + '</td><td>' + esc(r.orientation) + '</td><td>' +
      fmtNum(r.shading_depth_ft,1) + '</td><td>' + fmtNum(r.shelf_z_ft,1) + '</td><td>' + esc(r.glazing_product) + '</td><td>' +
      fmtNum(r.glazing_vt,2) + '</td><td>' + fmtNum(r.glazing_shgc,2) + '</td><td>' +
      fmtNum(r.sda_percent,2) + '</td><td>' + fmtNum(r.ase_new,2) + '</td></tr>';
  }}
  h += '</tbody></table></div><p class="note">Green row = daylight-first and/or glare-first pick (when both exist and match, one row).</p>';
  tbl.innerHTML = h;
}}
function init() {{
  const depths = uniqSortedDesc(LHS200_ROWS.map(r=>r.unit_depth_ft).filter(x=>x!=null));
  const ors = orientations(LHS200_ROWS);
  const depthSel = document.getElementById('depth');
  const orientSel = document.getElementById('orient');
  depthSel.innerHTML = depths.map(d=>'<option value="'+d+'">'+d+' ft</option>').join('');
  orientSel.innerHTML = ors.map(o=>'<option value="'+esc(o)+'">'+esc(o)+'</option>').join('');
  if (depths.length) depthSel.value = depths.includes(60) ? '60' : String(depths[0]);
  if (ors.length) orientSel.value = ors[0];
  document.getElementById('apply').addEventListener('click', render);
  document.addEventListener('keydown', e => {{ if (e.key === 'Enter' && (e.target===depthSel || e.target===orientSel)) {{ e.preventDefault(); render(); }}}});
  render();
}}
init();
</script>
</body>
</html>
"""

out = path.with_name("lhs200-filter-board.html")
out.write_text(html, encoding="utf-8")
print("Wrote", out, "bytes", out.stat().st_size)
