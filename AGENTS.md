# Project Context

This project analyzes wildfire data to identify patterns, risks, and practical insights for non-technical stakeholders who need clear evidence to support planning, response, and communication decisions.

# Environment And Tooling

Always use a Python virtual environment created with `uv`. Always maintain a `requirements.txt` file at the folder root. When a new library is introduced, add it to `requirements.txt` and install it via `uv`. Never install libraries ad-hoc.

# Project Structure

Use a folder named `src` for code and notebooks. Use a folder named `data` for datasets. Use a folder named `reports` for generated outputs.

# Output Preferences

For any stakeholder-facing report or visualization, default to a self-contained static HTML file saved in the `reports` folder. Inline the CSS. If charts are needed, load Chart.js or a similar library from a CDN. Every stakeholder output must include a clear title, a one-sentence headline finding, a scope line stating what data and time period the report covers, and a caveats and limitations section.

# Communication Style

Write for a non-technical audience using plain language, no jargon, and no emojis. Translate metrics into business terms. State what the analysis does not cover.

# Data Safety

Treat data as read-only. Never display individual personal information in stakeholder outputs. Synthetic or public data is safe to share.
