"""Build the browser edition: the same app as static files, run by Python inside the browser tab.

    python scripts/build_web.py [--output site]

The page loads Streamlit, DuckDB and the other libraries from the jsDelivr CDN at pinned versions and
then runs this project's code from app.zip. There is no server: files a visitor opens stay in their tab.
"""
import argparse
from importlib.metadata import version
from pathlib import Path
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[1]
STLITE = '1.14.0'
# Libraries with compiled parts come from Pyodide's own set, so they carry no version here.
COMPILED = ['duckdb', 'pandas', 'pyarrow', 'numpy', 'scipy', 'scikit-learn', 'statsmodels', 'jsonschema', 'httpx']
PURE = ['plotly', 'openpyxl', 'defusedxml', 'streamlit-ace']


def build(output):
    output = Path(output)
    shutil.rmtree(output, ignore_errors=True); output.mkdir(parents=True)
    with zipfile.ZipFile(output / 'app.zip', 'w', zipfile.ZIP_DEFLATED) as archive:
        archive.write(ROOT / 'app.py', 'app.py')
        for path in sorted((ROOT / 'src/insightpilot').rglob('*')):
            if path.is_file() and '__pycache__' not in path.parts:
                archive.write(path, path.relative_to(ROOT / 'src'))
    requirements = COMPILED + [f'{name}=={version(name)}' for name in PURE]
    page = (ROOT / 'web/index.html').read_text()
    page = page.replace('__STLITE__', STLITE).replace('__REQUIREMENTS__', repr(requirements))
    (output / 'index.html').write_text(page)
    (output / '.nojekyll').write_text('')      # GitHub Pages: serve files as they are
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--output', default=str(ROOT / 'site'))
    folder = build(parser.parse_args().output)
    print(f'Built {folder} ({sum(p.stat().st_size for p in folder.rglob("*") if p.is_file()) / 1024:,.0f} KB)')
