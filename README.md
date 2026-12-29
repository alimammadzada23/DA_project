# InsightPilot

**Turn a data file into dashboards, SQL answers and reports. Free, private and easy to follow.**

### [▶ Open InsightPilot in your browser](https://alimammadzada23.github.io/DA_project/)

Nothing to install and no account. Your files stay on your device.

![InsightPilot dashboard](docs/screenshots/dashboard.jpg)

*The data shown is invented sample data. Press “Try with sample data” to see the same page.*

## What you can do

- **Dashboard:** your main numbers, trends and highlights, with filters.
- **Charts & pivot:** compare groups, see how numbers spread, build pivot tables.
- **SQL:** query and join your files, starting from ready-made examples.
- **BI Studio:** report pages with DAX measures and slicers, like in Power BI.
- **Automatic report:** pick a column and get one complete statistical report.
- **Check & clean:** find problems, fix them in one click and undo any step.
- **Statistics:** tests, regression, forecasts, cohorts, funnels and clusters.
- **Reports:** collect your charts and download them as one file.

It opens CSV, Excel, Parquet and JSON files.

## How to use it

1. Drop in a file, or press **Try with sample data**.
2. Check how each column will be used, then press **Confirm and open dashboard**.
3. Explore with the menu on the left.
4. Press **Save Project** to keep your work. Nothing is saved until you do.

Light or dark mode follows your device. To switch, open the ⋮ menu at the top right.

## On your own computer

Install it if you have files over about 100 MB, want to connect databases, or want the AI analyst, which runs on your computer through [Ollama](https://ollama.com). You need [Git](https://git-scm.com/downloads) and [uv](https://docs.astral.sh/uv/getting-started/installation/):

```bash
git clone https://github.com/alimammadzada23/DA_project.git
cd DA_project
uv sync --locked
```

**On a Mac**, create an app icon once. After that you just click it; no Terminal window opens.

```bash
uv run python scripts/install_mac_app.py --desktop
```

**On Windows or Linux**, start it with:

```bash
uv run streamlit run app.py
```

## Learn more

- [Automatic report](docs/AUTOMATIC_ANALYSIS.md) and [every method behind it](docs/methods.md)
- [BI Studio: dashboards and DAX](docs/BI_STUDIO.md)
- [Working with large tables](docs/LARGE_DATA.md)
- [Everyday use on a Mac](docs/MAC_EVERYDAY_USE.md)
- [The browser edition](docs/WEB_EDITION.md)
- [Technical overview](docs/TECHNICAL_OVERVIEW.md)

Built with Python, Streamlit, DuckDB and Plotly. Run the tests with `uv sync --locked --extra test` and `uv run pytest -q`.
