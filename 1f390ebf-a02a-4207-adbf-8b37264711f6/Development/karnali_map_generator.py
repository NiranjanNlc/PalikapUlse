import json
import os
import pandas as pd

# ── 1. Load data ──────────────────────────────────────────────────────────────
scores_df = pd.read_parquet("palika_score.parquet")

with open("karnali_boundaries.geojson", "r", encoding="utf-8") as f:
    geojson = json.load(f)

# ── 2. Build a lookup: palika_canonical_id → {lgps, peer_rank_pct, name_en} ──
score_lookup = (
    scores_df[["palika_canonical_id", "lgps", "peer_rank_pct", "name_en"]]
    .drop_duplicates("palika_canonical_id")
    .set_index("palika_canonical_id")
    .to_dict("index")
)

# ── 3. Enrich GeoJSON features ────────────────────────────────────────────────
matched = 0
for feature in geojson.get("features", []):
    props = feature.get("properties", {})
    pid = props.get("palika_canonical_id")
    if pid and pid in score_lookup:
        row = score_lookup[pid]
        props["lgps"]          = round(float(row["lgps"]), 2)
        props["peer_rank_pct"] = round(float(row["peer_rank_pct"]), 2)
        props["name_en"]       = str(row["name_en"])
        matched += 1

print(f"Enriched {matched} / {len(geojson['features'])} features")

# ── 4. Serialise enriched GeoJSON for embedding ───────────────────────────────
geojson_str = json.dumps(geojson, ensure_ascii=False)

# ── 5. Build self-contained HTML ──────────────────────────────────────────────
html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <title>Karnali Governance Score Map</title>
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"
        integrity="sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY="
        crossorigin=""/>
  <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"
          integrity="sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV/XN/WLEo="
          crossorigin=""></script>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{ font-family: 'Segoe UI', Arial, sans-serif; background: #1a1a2e; }}
    #map {{ width: 100vw; height: 100vh; }}

    /* ── Legend ── */
    .legend {{
      background: rgba(20, 20, 40, 0.88);
      border: 1px solid rgba(255,255,255,0.15);
      border-radius: 8px;
      padding: 12px 16px;
      color: #e0e0e0;
      font-size: 13px;
      line-height: 1.6;
      box-shadow: 0 2px 12px rgba(0,0,0,0.5);
    }}
    .legend h4 {{
      margin-bottom: 8px;
      font-size: 14px;
      color: #ffffff;
      letter-spacing: 0.5px;
    }}
    .legend-bar {{
      width: 160px;
      height: 14px;
      border-radius: 4px;
      background: linear-gradient(to right, #d7191c, #fdae61, #ffffbf, #a6d96a, #1a9641);
      margin: 4px 0 2px;
      border: 1px solid rgba(255,255,255,0.2);
    }}
    .legend-labels {{
      display: flex;
      justify-content: space-between;
      font-size: 11px;
      color: #bbb;
    }}

    /* ── Tooltip / Popup ── */
    .leaflet-popup-content-wrapper {{
      background: rgba(20, 20, 40, 0.95);
      color: #e0e0e0;
      border-radius: 8px;
      border: 1px solid rgba(255,255,255,0.15);
      box-shadow: 0 4px 16px rgba(0,0,0,0.6);
    }}
    .leaflet-popup-tip {{ background: rgba(20, 20, 40, 0.95); }}
    .popup-title {{
      font-size: 14px;
      font-weight: 700;
      color: #fff;
      margin-bottom: 6px;
      border-bottom: 1px solid rgba(255,255,255,0.15);
      padding-bottom: 4px;
    }}
    .popup-row {{ display: flex; justify-content: space-between; gap: 12px; margin: 2px 0; font-size: 12px; }}
    .popup-label {{ color: #aaa; }}
    .popup-value {{ color: #f0c040; font-weight: 600; }}
    .leaflet-tooltip {{
      background: rgba(20,20,40,0.9);
      color: #fff;
      border: 1px solid rgba(255,255,255,0.2);
      border-radius: 6px;
      font-size: 12px;
      padding: 4px 8px;
      box-shadow: 0 2px 8px rgba(0,0,0,0.5);
    }}
    .leaflet-tooltip::before {{ display: none; }}
  </style>
</head>
<body>
  <div id="map"></div>
  <script>
  // ── Embedded GeoJSON ──────────────────────────────────────────────────────
  const geojsonData = {geojson_str};

  // ── Colour scale: red(0) → yellow(50) → green(100) ───────────────────────
  function lerp(a, b, t) {{
    return a + (b - a) * t;
  }}
  function lgpsColor(v) {{
    const val = Math.max(0, Math.min(100, v));
    let r, g, b;
    if (val <= 25) {{
      const t = val / 25;
      r = Math.round(lerp(215, 253, t));
      g = Math.round(lerp(25,  174, t));
      b = Math.round(lerp(28,   97, t));
    }} else if (val <= 50) {{
      const t = (val - 25) / 25;
      r = Math.round(lerp(253, 255, t));
      g = Math.round(lerp(174, 255, t));
      b = Math.round(lerp(97,  191, t));
    }} else if (val <= 75) {{
      const t = (val - 50) / 25;
      r = Math.round(lerp(255, 166, t));
      g = Math.round(lerp(255, 217, t));
      b = Math.round(lerp(191, 106, t));
    }} else {{
      const t = (val - 75) / 25;
      r = Math.round(lerp(166,  26, t));
      g = Math.round(lerp(217, 150, t));
      b = Math.round(lerp(106,  65, t));
    }}
    return `rgb(${{r}},${{g}},${{b}})`;
  }}

  function style(feature) {{
    const lgps = feature.properties.lgps;
    return {{
      fillColor:   lgps != null ? lgpsColor(lgps) : '#888',
      fillOpacity: 0.78,
      color:       'rgba(255,255,255,0.35)',
      weight:      1.2,
    }};
  }}

  // ── Map init ──────────────────────────────────────────────────────────────
  const map = L.map('map', {{
    center: [29.3, 82.2],
    zoom: 8,
    preferCanvas: true,
  }});

  L.tileLayer(
    'https://{{s}}.basemaps.cartocdn.com/dark_all/{{z}}/{{x}}/{{y}}{{r}}.png',
    {{
      attribution: '&copy; <a href="https://www.openstreetmap.org/">OSM</a> &copy; <a href="https://carto.com/">CARTO</a>',
      subdomains: 'abcd',
      maxZoom: 19,
    }}
  ).addTo(map);

  // ── GeoJSON layer ─────────────────────────────────────────────────────────
  L.geoJSON(geojsonData, {{
    style: style,
    onEachFeature: function(feature, layer) {{
      const p = feature.properties;
      const name    = p.name_en       || p.name || 'Unknown';
      const lgps    = p.lgps          != null ? p.lgps.toFixed(1)          : 'N/A';
      const rank    = p.peer_rank_pct != null ? p.peer_rank_pct.toFixed(1) : 'N/A';

      // Tooltip (hover)
      layer.bindTooltip(
        `<strong>${{name}}</strong><br>LGPS: ${{lgps}}`,
        {{ sticky: true, offset: [10, 0] }}
      );

      // Popup (click)
      layer.bindPopup(`
        <div class="popup-title">${{name}}</div>
        <div class="popup-row">
          <span class="popup-label">LGPS Score</span>
          <span class="popup-value">${{lgps}}</span>
        </div>
        <div class="popup-row">
          <span class="popup-label">Peer Rank %</span>
          <span class="popup-value">${{rank}}%</span>
        </div>
      `);

      // Highlight on hover
      layer.on({{
        mouseover: function(e) {{
          e.target.setStyle({{ weight: 2.5, color: '#fff', fillOpacity: 0.92 }});
          e.target.bringToFront();
        }},
        mouseout: function(e) {{
          geojsonLayer.resetStyle(e.target);
        }},
      }});
    }},
  }});

  // Keep reference for resetStyle
  const geojsonLayer = L.geoJSON(geojsonData, {{ style: style }}).addTo(map);

  // ── Legend ────────────────────────────────────────────────────────────────
  const legend = L.control({{ position: 'bottomright' }});
  legend.onAdd = function() {{
    const div = L.DomUtil.create('div', 'legend');
    div.innerHTML = `
      <h4>🏛 LGPS Score</h4>
      <div class="legend-bar"></div>
      <div class="legend-labels">
        <span>0 — Low</span>
        <span>50</span>
        <span>100 — High</span>
      </div>
    `;
    return div;
  }};
  legend.addTo(map);
  </script>
</body>
</html>
"""

# ── 6. Write output ───────────────────────────────────────────────────────────
out_path = "karnali_map.html"
with open(out_path, "w", encoding="utf-8") as f:
    f.write(html)
print(f"Map written -> {out_path}")

print(f"✅ Map written → {out_path}")
print(f"   File size : {os.path.getsize(out_path):,} bytes")