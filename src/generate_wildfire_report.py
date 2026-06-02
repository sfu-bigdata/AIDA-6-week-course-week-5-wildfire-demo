from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "CANADA_WILDFIRES.csv"
REPORT_PATH = ROOT / "reports" / "wildfire_manager_summary.html"


def pct(value: float) -> str:
    return f"{value:.1f}%"


def whole(value: float) -> str:
    return f"{value:,.0f}"


def clean_wildfire_data(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, float]]:
    rows_before = len(df)
    duplicates = int(df.duplicated().sum())

    clean = df.drop_duplicates().dropna(subset=["REP_DATE", "LATITUDE", "LONGITUDE"]).copy()
    clean["SIZE_HA"] = pd.to_numeric(clean["SIZE_HA"], errors="coerce").fillna(0)
    clean["CAUSE"] = clean["CAUSE"].fillna("U")
    clean["REP_DATE"] = pd.to_datetime(clean["REP_DATE"], errors="coerce")
    clean["REPORT_YEAR"] = clean["REP_DATE"].dt.year
    clean["REPORT_MONTH"] = clean["REP_DATE"].dt.month

    q1 = clean["SIZE_HA"].quantile(0.25)
    q3 = clean["SIZE_HA"].quantile(0.75)
    upper_bound = q3 + 3 * (q3 - q1)
    outlier_count = int((clean["SIZE_HA"] > upper_bound).sum())
    clean["SIZE_HA_CAPPED"] = clean["SIZE_HA"].clip(upper=upper_bound)

    season_map = {
        1: "Winter",
        2: "Winter",
        3: "Spring",
        4: "Spring",
        5: "Spring",
        6: "Summer",
        7: "Summer",
        8: "Summer",
        9: "Fall",
        10: "Fall",
        11: "Fall",
        12: "Winter",
    }
    cause_mapping = {
        "H": "Human-caused",
        "L": "Lightning-caused",
        "U": "Undetermined",
        "H-PB": "Prescribed burn",
        "RE": "Reclaimed",
    }

    clean["SEASON"] = clean["REPORT_MONTH"].map(season_map).fillna("Unknown")
    clean["CAUSE_LABEL"] = clean["CAUSE"].map(cause_mapping).fillna(clean["CAUSE"])
    clean["REGION"] = clean["LATITUDE"].apply(
        lambda lat: "Southern Canada"
        if lat < 55
        else "Central Canada"
        if lat < 65
        else "Northern Canada"
    )
    clean["DECADE"] = (clean["REPORT_YEAR"] // 10 * 10).astype("Int64").astype(str) + "s"

    stats = {
        "rows_before": rows_before,
        "rows_after": len(clean),
        "duplicates": duplicates,
        "rows_removed": rows_before - len(clean),
        "rows_removed_pct": (rows_before - len(clean)) / rows_before * 100,
        "size_cap": upper_bound,
        "outlier_count": outlier_count,
        "outlier_pct": outlier_count / len(clean) * 100,
        "zero_size_count": int((clean["SIZE_HA"] == 0).sum()),
        "zero_size_pct": (clean["SIZE_HA"] == 0).mean() * 100,
        "date_min": clean["REP_DATE"].min(),
        "date_max": clean["REP_DATE"].max(),
        "pre_1950_count": int((clean["REPORT_YEAR"] < 1950).sum()),
    }
    return clean, stats


def table_rows(records: list[dict[str, object]], columns: list[tuple[str, str]]) -> str:
    rows = []
    for record in records:
        cells = "".join(f"<td>{record[key]}</td>" for key, _ in columns)
        rows.append(f"<tr>{cells}</tr>")
    headers = "".join(f"<th>{label}</th>" for _, label in columns)
    return f"<thead><tr>{headers}</tr></thead><tbody>{''.join(rows)}</tbody>"


def main() -> None:
    df = pd.read_csv(DATA_PATH)
    clean, stats = clean_wildfire_data(df)

    season_order = ["Winter", "Spring", "Summer", "Fall"]
    month_names = {
        1: "Jan",
        2: "Feb",
        3: "Mar",
        4: "Apr",
        5: "May",
        6: "Jun",
        7: "Jul",
        8: "Aug",
        9: "Sep",
        10: "Oct",
        11: "Nov",
        12: "Dec",
    }

    season_counts = clean["SEASON"].value_counts().reindex(season_order, fill_value=0)
    cause_counts = clean["CAUSE_LABEL"].value_counts()
    region_counts = clean["REGION"].value_counts().reindex(
        ["Southern Canada", "Central Canada", "Northern Canada"], fill_value=0
    )
    month_counts = clean.groupby("REPORT_MONTH").size().reindex(range(1, 13), fill_value=0)

    decade_counts = (
        clean[clean["REPORT_YEAR"] >= 1950]
        .groupby("DECADE")
        .size()
        .sort_index()
    )
    raw_area_by_year = (
        clean.groupby("REPORT_YEAR")["SIZE_HA"]
        .sum()
        .sort_values(ascending=False)
        .head(8)
        .sort_index()
    )

    top_year = int(clean.groupby("REPORT_YEAR").size().idxmax())
    top_year_count = int(clean.groupby("REPORT_YEAR").size().max())
    top_month = int(month_counts.idxmax())
    top_month_count = int(month_counts.max())

    total_records = len(clean)
    summer_spring_pct = (season_counts["Summer"] + season_counts["Spring"]) / total_records * 100
    human_pct = cause_counts["Human-caused"] / total_records * 100
    lightning_pct = cause_counts["Lightning-caused"] / total_records * 100
    south_pct = region_counts["Southern Canada"] / total_records * 100
    central_pct = region_counts["Central Canada"] / total_records * 100

    cause_area = clean.groupby("CAUSE_LABEL")["SIZE_HA_CAPPED"].sum().sort_values(ascending=False)
    lightning_area_pct = cause_area.get("Lightning-caused", 0) / cause_area.sum() * 100
    human_area_pct = cause_area.get("Human-caused", 0) / cause_area.sum() * 100

    summary_cards = [
        ("Records analyzed", whole(total_records), f"{pct(stats['rows_removed_pct'])} removed during cleaning"),
        ("Main season", pct(summer_spring_pct), "of records are in spring or summer"),
        ("Largest cause group", pct(human_pct), "of records are human-caused"),
        ("Largest location group", pct(south_pct), "of records are in Southern Canada"),
    ]

    season_records = [
        {
            "season": season,
            "records": whole(count),
            "share": pct(count / total_records * 100),
        }
        for season, count in season_counts.items()
    ]
    cause_records = [
        {
            "cause": cause,
            "records": whole(count),
            "share": pct(count / total_records * 100),
        }
        for cause, count in cause_counts.items()
    ]
    region_records = [
        {
            "region": region,
            "records": whole(count),
            "share": pct(count / total_records * 100),
        }
        for region, count in region_counts.items()
    ]
    top_year_records = [
        {
            "year": int(year),
            "records": whole(row["records"]),
            "reported_area": f"{row['reported_area'] / 1_000_000:.1f} million ha",
        }
        for year, row in (
            clean.groupby("REPORT_YEAR")
            .agg(records=("FID", "count"), reported_area=("SIZE_HA", "sum"))
            .sort_values("reported_area", ascending=False)
            .head(5)
            .iterrows()
        )
    ]

    chart_data = {
        "season": {
            "labels": season_counts.index.tolist(),
            "values": season_counts.astype(int).tolist(),
        },
        "cause": {
            "labels": cause_counts.index.tolist(),
            "values": cause_counts.astype(int).tolist(),
        },
        "region": {
            "labels": region_counts.index.tolist(),
            "values": region_counts.astype(int).tolist(),
        },
        "month": {
            "labels": [month_names[i] for i in range(1, 13)],
            "values": month_counts.astype(int).tolist(),
        },
        "decade": {
            "labels": decade_counts.index.tolist(),
            "values": decade_counts.astype(int).tolist(),
        },
        "topAreaYears": {
            "labels": [str(int(year)) for year in raw_area_by_year.index],
            "values": (raw_area_by_year / 1_000_000).round(2).tolist(),
        },
    }

    card_html = "".join(
        f"""
        <div class="metric">
          <span>{label}</span>
          <strong>{value}</strong>
          <small>{note}</small>
        </div>
        """
        for label, value, note in summary_cards
    )

    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Canada Wildfire Analysis Summary</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <style>
    :root {{
      --ink: #1d2528;
      --muted: #56646a;
      --line: #d9e1df;
      --panel: #f7f8f5;
      --accent: #b63b2e;
      --accent-2: #2f6f73;
      --accent-3: #6f5b2f;
      --accent-4: #3d5f96;
      --paper: #ffffff;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      color: var(--ink);
      background: #edf1ee;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      line-height: 1.5;
    }}
    main {{
      max-width: 1120px;
      margin: 0 auto;
      background: var(--paper);
      min-height: 100vh;
      padding: 40px;
    }}
    header {{
      border-bottom: 1px solid var(--line);
      padding-bottom: 24px;
      margin-bottom: 28px;
    }}
    h1 {{
      font-size: 34px;
      line-height: 1.15;
      margin: 0 0 14px;
      letter-spacing: 0;
    }}
    h2 {{
      font-size: 22px;
      margin: 34px 0 12px;
      letter-spacing: 0;
    }}
    h3 {{
      font-size: 16px;
      margin: 0 0 10px;
      letter-spacing: 0;
    }}
    p {{
      margin: 0 0 14px;
      color: var(--muted);
    }}
    .headline {{
      color: var(--ink);
      font-size: 20px;
      max-width: 880px;
      margin-bottom: 12px;
    }}
    .scope {{
      border-left: 4px solid var(--accent-2);
      padding: 10px 14px;
      background: var(--panel);
      color: var(--ink);
      margin-top: 18px;
    }}
    .metrics {{
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 14px;
      margin: 22px 0 4px;
    }}
    .metric {{
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 16px;
      min-height: 126px;
      background: #fbfcfa;
    }}
    .metric span, .metric small {{
      display: block;
      color: var(--muted);
      font-size: 13px;
    }}
    .metric strong {{
      display: block;
      font-size: 28px;
      margin: 8px 0 6px;
      color: var(--accent);
      letter-spacing: 0;
    }}
    .findings {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 16px;
      margin-top: 16px;
    }}
    .finding {{
      border-top: 3px solid var(--accent-2);
      background: var(--panel);
      padding: 16px;
      border-radius: 8px;
    }}
    .finding p {{
      margin-bottom: 0;
    }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 22px;
      margin-top: 18px;
    }}
    .chart-box {{
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 18px;
      background: #ffffff;
      min-height: 340px;
    }}
    .chart-wrap {{
      position: relative;
      height: 250px;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      margin-top: 10px;
      font-size: 14px;
    }}
    th, td {{
      border-bottom: 1px solid var(--line);
      padding: 9px 8px;
      text-align: left;
    }}
    th {{
      color: var(--muted);
      font-weight: 650;
      background: #f7f8f5;
    }}
    .note {{
      font-size: 13px;
      color: var(--muted);
      margin-top: 10px;
    }}
    .section-band {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 18px;
      margin-top: 12px;
    }}
    ul {{
      margin: 10px 0 0;
      padding-left: 20px;
      color: var(--muted);
    }}
    li {{ margin-bottom: 8px; }}
    .footer {{
      border-top: 1px solid var(--line);
      margin-top: 34px;
      padding-top: 16px;
      font-size: 13px;
      color: var(--muted);
    }}
    @media (max-width: 820px) {{
      main {{ padding: 22px; }}
      .metrics, .findings, .grid {{ grid-template-columns: 1fr; }}
      h1 {{ font-size: 28px; }}
      .headline {{ font-size: 18px; }}
    }}
  </style>
</head>
<body>
  <main>
    <header>
      <h1>Canada Wildfire Analysis Summary</h1>
      <p class="headline">Recorded wildfire activity is concentrated in spring and summer, mostly in Southern Canada, with human-caused fires representing the largest prevention opportunity.</p>
      <p class="scope"><strong>Scope:</strong> This report summarizes <strong>{whole(stats['rows_after'])}</strong> cleaned records from <code>CANADA_WILDFIRES.csv</code>. The file contains report dates from <strong>{stats['date_min'].strftime('%B %-d, %Y')}</strong> through <strong>{stats['date_max'].strftime('%B %-d, %Y')}</strong>; the source dataset is described as 1950-2021, and <strong>{whole(stats['pre_1950_count'])}</strong> records before 1950 were kept because they are present in the file.</p>
      <div class="metrics">{card_html}</div>
    </header>

    <section>
      <h2>What We Found</h2>
      <div class="findings">
        <div class="finding">
          <h3>Readiness should peak before and during summer.</h3>
          <p>Spring and summer account for <strong>{pct(summer_spring_pct)}</strong> of records. July alone has <strong>{whole(top_month_count)}</strong> records, the highest month in the file.</p>
        </div>
        <div class="finding">
          <h3>Prevention can reduce a large share of incidents.</h3>
          <p>Human-caused fires make up <strong>{pct(human_pct)}</strong> of records, compared with <strong>{pct(lightning_pct)}</strong> for lightning-caused fires. This points to public behavior, safe work practices, and enforcement as practical levers.</p>
        </div>
        <div class="finding">
          <h3>Most recorded fires are in the south, but area risk is not only southern.</h3>
          <p>Southern Canada holds <strong>{pct(south_pct)}</strong> of records and Central Canada holds <strong>{pct(central_pct)}</strong>. Using the notebook's capped fire-size values, lightning-caused and human-caused fires contribute almost the same share of comparison area: <strong>{pct(lightning_area_pct)}</strong> and <strong>{pct(human_area_pct)}</strong>.</p>
        </div>
        <div class="finding">
          <h3>The busiest recorded year was 1989.</h3>
          <p>The cleaned file shows <strong>{whole(top_year_count)}</strong> records in <strong>{top_year}</strong>, more than any other year. The 1980s and 1990s are the highest-volume decades in this file.</p>
        </div>
      </div>
    </section>

    <section>
      <h2>Charts</h2>
      <div class="grid">
        <div class="chart-box">
          <h3>Wildfire records by month</h3>
          <div class="chart-wrap"><canvas id="monthChart"></canvas></div>
          <p class="note">This shows workload timing. It counts records, not cost or damage.</p>
        </div>
        <div class="chart-box">
          <h3>Wildfire records by stated cause</h3>
          <div class="chart-wrap"><canvas id="causeChart"></canvas></div>
          <p class="note">Undetermined records are kept as their own category.</p>
        </div>
        <div class="chart-box">
          <h3>Wildfire records by decade</h3>
          <div class="chart-wrap"><canvas id="decadeChart"></canvas></div>
          <p class="note">The chart starts at the 1950s to match the source dataset title.</p>
        </div>
        <div class="chart-box">
          <h3>Top reported area years</h3>
          <div class="chart-wrap"><canvas id="areaChart"></canvas></div>
          <p class="note">This uses raw reported hectares from the file. It should not be treated as an official area-burned total.</p>
        </div>
      </div>
    </section>

    <section>
      <h2>Key Tables</h2>
      <div class="grid">
        <div>
          <h3>Season pattern</h3>
          <table>{table_rows(season_records, [('season', 'Season'), ('records', 'Records'), ('share', 'Share')])}</table>
        </div>
        <div>
          <h3>Location pattern</h3>
          <table>{table_rows(region_records, [('region', 'Region'), ('records', 'Records'), ('share', 'Share')])}</table>
        </div>
        <div>
          <h3>Cause pattern</h3>
          <table>{table_rows(cause_records, [('cause', 'Cause'), ('records', 'Records'), ('share', 'Share')])}</table>
        </div>
        <div>
          <h3>Largest years by reported area</h3>
          <table>{table_rows(top_year_records, [('year', 'Year'), ('records', 'Records'), ('reported_area', 'Reported area')])}</table>
        </div>
      </div>
    </section>

    <section>
      <h2>Recommended Message To Send</h2>
      <div class="section-band">
        <p>The analysis shows that wildfire workload is highly seasonal and geographically concentrated. About <strong>{pct(summer_spring_pct)}</strong> of records occur in spring or summer, and <strong>{pct(south_pct)}</strong> are in Southern Canada. Human-caused fires are the largest category at <strong>{pct(human_pct)}</strong> of records, which means prevention and public guidance are practical areas to focus on. The biggest limitation is that fire-size values are highly uneven, so the area-burned charts should be used for directional context, not official reporting.</p>
      </div>
    </section>

    <section>
      <h2>Caveats And Limitations</h2>
      <ul>
        <li>The notebook caps very large fire-size values at <strong>{stats['size_cap']:.1f} hectares</strong> for comparison charts. That makes patterns easier to see, but it means capped area values are not official total hectares burned.</li>
        <li>The raw file contains <strong>{whole(stats['zero_size_count'])}</strong> records with a fire size of zero. These were kept, so count-based findings are stronger than average-size findings.</li>
        <li>The region field is a simple latitude grouping created for analysis. It is not an official provincial, operational, or ecological boundary.</li>
        <li>This analysis does not forecast future fires and does not include weather, fuel conditions, suppression activity, evacuation impact, health impact, property loss, or response cost.</li>
        <li>No individual personal information is shown. The source is a public wildfire dataset.</li>
      </ul>
    </section>

    <p class="footer">Prepared from the project notebook and local dataset on {date.today().strftime('%B %-d, %Y')}.</p>
  </main>

  <script>
    const chartData = {json.dumps(chart_data)};
    Chart.defaults.font.family = '-apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif';
    Chart.defaults.color = '#1d2528';

    const palette = ['#b63b2e', '#2f6f73', '#6f5b2f', '#3d5f96', '#8b4b76', '#607d3b'];

    function barChart(id, labels, values, label, color) {{
      return new Chart(document.getElementById(id), {{
        type: 'bar',
        data: {{
          labels,
          datasets: [{{
            label,
            data: values,
            backgroundColor: color,
            borderColor: color,
            borderWidth: 1
          }}]
        }},
        options: {{
          responsive: true,
          maintainAspectRatio: false,
          plugins: {{
            legend: {{ display: false }},
            tooltip: {{
              callbacks: {{
                label: (ctx) => `${{ctx.dataset.label}}: ${{Number(ctx.raw).toLocaleString()}}`
              }}
            }}
          }},
          scales: {{
            x: {{ grid: {{ display: false }} }},
            y: {{
              beginAtZero: true,
              ticks: {{ callback: (value) => Number(value).toLocaleString() }}
            }}
          }}
        }}
      }});
    }}

    barChart('monthChart', chartData.month.labels, chartData.month.values, 'Records', '#b63b2e');
    barChart('decadeChart', chartData.decade.labels, chartData.decade.values, 'Records', '#2f6f73');
    barChart('areaChart', chartData.topAreaYears.labels, chartData.topAreaYears.values, 'Million hectares', '#6f5b2f');

    new Chart(document.getElementById('causeChart'), {{
      type: 'doughnut',
      data: {{
        labels: chartData.cause.labels,
        datasets: [{{
          data: chartData.cause.values,
          backgroundColor: palette,
          borderColor: '#ffffff',
          borderWidth: 2
        }}]
      }},
      options: {{
        responsive: true,
        maintainAspectRatio: false,
        plugins: {{
          legend: {{ position: 'bottom' }},
          tooltip: {{
            callbacks: {{
              label: (ctx) => `${{ctx.label}}: ${{Number(ctx.raw).toLocaleString()}} records`
            }}
          }}
        }}
      }}
    }});
  </script>
</body>
</html>
"""

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(html, encoding="utf-8")
    print(f"Wrote {REPORT_PATH}")


if __name__ == "__main__":
    main()
