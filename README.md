# Week 5 Demo — Your Project Spine (`AGENTS.md`) & Shareable Static HTML Reports

A live-demo project from the **Applied AI in Data Analytics** (6-week) course at SFU's Big Data Hub.

It shows two ideas working together:

1. **A project spine** — an [`AGENTS.md`](AGENTS.md) file at the folder root that consolidates your project's standing rules (tooling, structure, audience, output format, data safety). An AI coding assistant reads it automatically on every prompt, so you stop re-explaining the same context every time.
2. **Lightweight communication** — turning analysis into a self-contained **static HTML report** you can email or drop into Teams. One file, opens in any browser, no Python or install required to view.

## The idea in one line

Write your rules down **once** in the spine, and short, plain-English prompts produce polished, standards-compliant output every time. The prompts stay tiny because the foundation does the work.

## What's here

```
.
├── AGENTS.md                    # The project spine — rules read automatically by the AI
├── requirements.txt             # pandas, numpy, matplotlib, seaborn
├── data/
│   └── CANADA_WILDFIRES.csv     # Canada wildfires dataset (1950–2021), public data
├── src/
│   ├── 3_1_wildfire_eda_completed_for_breakout.ipynb   # The EDA notebook
│   ├── generate_wildfire_report.py                     # Builds the v1 stakeholder report
│   └── generate_wildfire_report_v2.py                  # v2 — adds a map of fire locations
└── reports/
    ├── wildfire_manager_summary.html      # Shareable report (v1)
    └── wildfire_manager_summary_v2.html   # Same report, iterated to add a map section
```

The two report versions demonstrate how cheap iteration is: a follow-up request ("can we add a map?") becomes one more prompt and one more section — the title, scope line, and caveats are preserved.

## Run it

```bash
uv venv
uv pip install -r requirements.txt
uv run python src/generate_wildfire_report.py      # regenerates reports/wildfire_manager_summary.html
```

Then open the generated file in `reports/` in any browser.

## Use the spine in your own work

Copy [`AGENTS.md`](AGENTS.md) into a new project folder and adapt it: change the project description, update the audience, add anything project-specific. Whenever you catch yourself re-explaining something to the AI, that explanation belongs in the spine.

## Data

`CANADA_WILDFIRES.csv` is derived from the **Canadian National Fire Database (NFDB) point data**, published through the Canadian Wildland Fire Information System (CWFIS) by Natural Resources Canada, Canadian Forest Service.

- Source: [Canadian Wildland Fire Information System — Datamart](https://cwfis.cfs.nrcan.gc.ca/datamart) (NFDB point data)
- Coverage: wildfires reported in Canada between **1950 and 2021**; it does not include the 2022–2024 fire seasons.

This is public data used here for teaching purposes.

---

*Course demo for the **Applied AI in Data Analytics** (6-week) program at the SFU. Provided for educational use. Wildfire data © Natural Resources Canada (NFDB), used under its open licence terms.*