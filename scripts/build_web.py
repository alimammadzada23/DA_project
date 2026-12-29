"""Build the browser edition: the same app as static files, run by Python inside the browser tab.

    python scripts/build_web.py [--output site]

The page loads Streamlit, DuckDB and the other libraries from the jsDelivr CDN at pinned versions and
then runs this project's code from app.zip. There is no server: files a visitor opens stay in their tab.
"""
import argparse
from importlib.metadata import version
import json
from pathlib import Path
import shutil
import tomllib
import zipfile

ROOT = Path(__file__).resolve().parents[1]
STLITE = '1.14.0'
# Libraries with compiled parts come from Pyodide's own set, so they carry no version here.
COMPILED = ['duckdb', 'pandas', 'pyarrow', 'numpy', 'scipy', 'scikit-learn', 'statsmodels', 'jsonschema', 'httpx']
PURE = ['plotly', 'openpyxl', 'defusedxml']       # the coloured SQL editor loads its themes from a server, so it stays out

ENTRY = '''"""Entry point of the browser edition."""
import os

os.environ.setdefault('INSIGHTPILOT_WORKSPACE_ROOT', '/projects')      # kept in this browser's own storage
from insightpilot.workspace_ui import main

main()
'''


def flat(values, prefix=''):
    """Nested sections such as [theme.light.sidebar] as dotted option names."""
    result = {}
    for key, value in values.items(): result |= flat(value, prefix + key + '.') if isinstance(value, dict) else {prefix + key: value}
    return result


def settings():
    """The same Streamlit settings as the local app, as flat option names."""
    config = tomllib.loads((ROOT / '.streamlit/config.toml').read_text())
    return flat(config) | {'client.toolbarMode': 'viewer', 'server.maxUploadSize': 200}


def build(output):
    output = Path(output)
    shutil.rmtree(output, ignore_errors=True); output.mkdir(parents=True)
    with zipfile.ZipFile(output / 'app.zip', 'w', zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('web_app.py', ENTRY)
        for path in sorted((ROOT / 'src/insightpilot').rglob('*')):
            if path.is_file() and '__pycache__' not in path.parts:
                archive.write(path, path.relative_to(ROOT / 'src'))
    requirements = COMPILED + [f'{name}=={version(name)}' for name in PURE]
    page = (ROOT / 'web/index.html').read_text()
    page = page.replace('__STLITE__', STLITE).replace('__REQUIREMENTS__', json.dumps(requirements)).replace('__CONFIG__', json.dumps(settings()))
    (output / 'index.html').write_text(page)
    (output / '.nojekyll').write_text('')      # GitHub Pages: serve files as they are
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--output', default=str(ROOT / 'site'))
    folder = build(parser.parse_args().output)
    print(f'Built {folder} ({sum(p.stat().st_size for p in folder.rglob("*") if p.is_file()) / 1024:,.0f} KB)')
