from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

try:
    from generate_wildfire_report import DATA_PATH, REPORT_PATH, ROOT, clean_wildfire_data
except ModuleNotFoundError:
    from src.generate_wildfire_report import DATA_PATH, REPORT_PATH, ROOT, clean_wildfire_data


V2_REPORT_PATH = ROOT / "reports" / "wildfire_manager_summary_v2.html"


def build_fire_points(clean: pd.DataFrame) -> tuple[list[list[float | int]], list[str]]:
    cause_order = [
        "Human-caused",
        "Lightning-caused",
        "Undetermined",
        "Prescribed burn",
        "Reclaimed",
    ]
    cause_lookup = {cause: index for index, cause in enumerate(cause_order)}

    map_data = clean[["LATITUDE", "LONGITUDE", "CAUSE_LABEL"]].dropna().copy()
    map_data = map_data[
        map_data["LATITUDE"].between(40, 85) & map_data["LONGITUDE"].between(-150, -40)
    ]
    map_data["CAUSE_INDEX"] = map_data["CAUSE_LABEL"].map(cause_lookup).fillna(2).astype(int)
    map_data["LATITUDE"] = map_data["LATITUDE"].round(3)
    map_data["LONGITUDE"] = map_data["LONGITUDE"].round(3)

    points = map_data[["LATITUDE", "LONGITUDE", "CAUSE_INDEX"]].values.tolist()
    return points, cause_order


def main() -> None:
    if not REPORT_PATH.exists():
        raise FileNotFoundError(f"Expected base report at {REPORT_PATH}")

    df = pd.read_csv(DATA_PATH)
    clean, _ = clean_wildfire_data(df)
    fire_points, cause_order = build_fire_points(clean)

    html = REPORT_PATH.read_text(encoding="utf-8")

    leaflet_assets = """  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.css">
  <script src="https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.js"></script>
"""
    html = html.replace(
        '  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>\n',
        '  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>\n' + leaflet_assets,
        1,
    )

    map_css = """
    .map-section-intro {
      max-width: 880px;
    }
    .map-layout {
      display: grid;
      grid-template-columns: minmax(0, 1fr) 280px;
      gap: 18px;
      align-items: stretch;
      margin-top: 16px;
    }
    .map-frame {
      border: 1px solid var(--line);
      border-radius: 8px;
      overflow: hidden;
      background: #dfe8e4;
      min-height: 540px;
    }
    #fireMap {
      height: 540px;
      width: 100%;
    }
    .fire-point-layer {
      pointer-events: none;
    }
    .map-side {
      border: 1px solid var(--line);
      border-radius: 8px;
      background: #fbfcfa;
      padding: 16px;
    }
    .map-stat {
      border-bottom: 1px solid var(--line);
      padding-bottom: 12px;
      margin-bottom: 14px;
    }
    .map-stat strong {
      display: block;
      color: var(--accent);
      font-size: 26px;
      letter-spacing: 0;
    }
    .cause-filter {
      display: flex;
      align-items: center;
      gap: 8px;
      margin: 9px 0;
      color: var(--ink);
      font-size: 14px;
    }
    .cause-filter input {
      width: 16px;
      height: 16px;
      accent-color: var(--accent-2);
    }
    .legend-dot {
      width: 10px;
      height: 10px;
      border-radius: 50%;
      display: inline-block;
      flex: 0 0 auto;
    }
    .map-note {
      font-size: 13px;
      color: var(--muted);
      margin-top: 14px;
    }
    @media (max-width: 820px) {
      .map-layout { grid-template-columns: 1fr; }
      .map-frame, #fireMap { min-height: 420px; height: 420px; }
    }
"""
    html = html.replace("    @media (max-width: 820px) {\n", map_css + "    @media (max-width: 820px) {\n", 1)

    map_section = f"""
    <section>
      <h2>Fire Location Map</h2>
      <p class="map-section-intro">The map shows one point for each cleaned wildfire record with usable latitude and longitude. Colors show the stated cause, so the map can be used to compare where human-caused and lightning-caused fires are concentrated.</p>
      <div class="map-layout">
        <div class="map-frame">
          <div id="fireMap" aria-label="Map of wildfire records across Canada"></div>
        </div>
        <aside class="map-side" aria-label="Map controls and notes">
          <div class="map-stat">
            <span>Mapped records</span>
            <strong>{len(fire_points):,}</strong>
            <small>cleaned fire locations</small>
          </div>
          <h3>Show causes</h3>
          <div id="causeFilters"></div>
          <p class="map-note">Pan and zoom to inspect locations. Points are drawn on a canvas layer so the browser can display the full dataset more smoothly.</p>
          <p class="map-note">Coordinates are rounded to three decimals for browser performance. This is still detailed enough for national and regional review.</p>
        </aside>
      </div>
    </section>

"""
    html = html.replace("    <section>\n      <h2>Key Tables</h2>", map_section + "    <section>\n      <h2>Key Tables</h2>", 1)

    map_js = f"""

    const firePointCauses = {json.dumps(cause_order)};
    const firePointColors = ['#b63b2e', '#2f6f73', '#6f5b2f', '#3d5f96', '#8b4b76'];
    const firePoints = {json.dumps(fire_points, separators=(',', ':'))};

    const fireMap = L.map('fireMap', {{
      preferCanvas: true,
      zoomControl: true,
      maxBounds: [[38, -170], [86, -35]],
      maxBoundsViscosity: 0.7
    }}).setView([58.5, -105], 3);

    L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{
      maxZoom: 10,
      attribution: '&copy; OpenStreetMap contributors'
    }}).addTo(fireMap);

    const activeCauseIndexes = new Set(firePointCauses.map((_, index) => index));

    const FireCanvasLayer = L.Layer.extend({{
      onAdd(map) {{
        this._map = map;
        this._canvas = L.DomUtil.create('canvas', 'fire-point-layer');
        this._canvas.style.position = 'absolute';
        map.getPanes().overlayPane.appendChild(this._canvas);
        map.on('moveend zoomend resize', this._reset, this);
        this._reset();
      }},
      onRemove(map) {{
        map.off('moveend zoomend resize', this._reset, this);
        this._canvas.remove();
      }},
      redraw() {{
        this._draw();
      }},
      _reset() {{
        const size = this._map.getSize();
        const topLeft = this._map.containerPointToLayerPoint([0, 0]);
        const ratio = window.devicePixelRatio || 1;
        L.DomUtil.setPosition(this._canvas, topLeft);
        this._canvas.width = size.x * ratio;
        this._canvas.height = size.y * ratio;
        this._canvas.style.width = `${{size.x}}px`;
        this._canvas.style.height = `${{size.y}}px`;
        this._canvas.getContext('2d').setTransform(ratio, 0, 0, ratio, 0, 0);
        this._draw();
      }},
      _draw() {{
        const canvas = this._canvas;
        const ctx = canvas.getContext('2d');
        const size = this._map.getSize();
        const bounds = this._map.getBounds().pad(0.05);
        const zoom = this._map.getZoom();
        const radius = zoom >= 7 ? 2.1 : zoom >= 5 ? 1.6 : 1.15;
        let visibleCount = 0;

        ctx.clearRect(0, 0, size.x, size.y);
        ctx.globalAlpha = zoom >= 6 ? 0.58 : 0.38;

        for (const point of firePoints) {{
          const causeIndex = point[2];
          if (!activeCauseIndexes.has(causeIndex)) continue;
          const lat = point[0];
          const lon = point[1];
          if (!bounds.contains([lat, lon])) continue;

          const projected = this._map.latLngToContainerPoint([lat, lon]);
          ctx.fillStyle = firePointColors[causeIndex] || '#56646a';
          ctx.beginPath();
          ctx.arc(projected.x, projected.y, radius, 0, Math.PI * 2);
          ctx.fill();
          visibleCount += 1;
        }}

        const mappedCount = document.getElementById('mappedVisibleCount');
        if (mappedCount) mappedCount.textContent = visibleCount.toLocaleString();
      }}
    }});

    const fireLayer = new FireCanvasLayer();
    fireLayer.addTo(fireMap);

    const filters = document.getElementById('causeFilters');
    firePointCauses.forEach((cause, index) => {{
      const label = document.createElement('label');
      label.className = 'cause-filter';
      label.innerHTML = `
        <input type="checkbox" checked data-cause-index="${{index}}">
        <span class="legend-dot" style="background:${{firePointColors[index]}}"></span>
        <span>${{cause}}</span>
      `;
      filters.appendChild(label);
    }});

    filters.addEventListener('change', (event) => {{
      const input = event.target;
      if (!input.matches('input[type="checkbox"]')) return;
      const index = Number(input.dataset.causeIndex);
      if (input.checked) {{
        activeCauseIndexes.add(index);
      }} else {{
        activeCauseIndexes.delete(index);
      }}
      fireLayer.redraw();
    }});

    const visibleNote = document.createElement('p');
    visibleNote.className = 'map-note';
    visibleNote.innerHTML = 'Visible in current map view: <strong id="mappedVisibleCount">0</strong> records.';
    document.querySelector('.map-side').appendChild(visibleNote);
    setTimeout(() => {{
      fireMap.invalidateSize();
      fireLayer.redraw();
    }}, 200);
"""
    html = html.replace("\n  </script>\n</body>", map_js + "\n  </script>\n</body>", 1)

    html = html.replace(
        "<title>Canada Wildfire Analysis Summary</title>",
        "<title>Canada Wildfire Analysis Summary V2</title>",
        1,
    )
    html = html.replace(
        "<h1>Canada Wildfire Analysis Summary</h1>",
        "<h1>Canada Wildfire Analysis Summary V2</h1>",
        1,
    )

    V2_REPORT_PATH.write_text(html, encoding="utf-8")
    print(f"Wrote {V2_REPORT_PATH}")


if __name__ == "__main__":
    main()
