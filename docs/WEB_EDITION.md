# The browser edition

The web page runs the same Python code as the installed app, inside the browser tab. There is no
server: the page loads [stlite](https://github.com/whitphx/stlite) (Streamlit on Pyodide), DuckDB,
pandas, scikit-learn and the other libraries from the jsDelivr CDN and PyPI at pinned versions, then this
project's code from `app.zip`.

- **Privacy:** files you open are read inside the tab and are not uploaded. The page does download the
  libraries above, so the first visit needs an internet connection.
- **Saved projects** are kept in that browser on that device. Clearing the site's data removes them, so
  download reports you want to keep.
- **First visit:** about a minute, depending on the connection. Later visits took 13 to 40 seconds in testing.

## Differences from the installed app

| | Browser | Installed |
| --- | --- | --- |
| File size | up to 200 MB; about 100 MB works well | up to 100 million rows |
| Folders, databases, web APIs, event logs | no | yes |
| AI analyst with a local model | no (standard analysis works) | yes, with Ollama |
| Coloured SQL editor | plain code box | yes |
| Query time limit | none; reload the page to stop a query | yes |

## Build and publish

`python scripts/build_web.py` writes the page to `site/`. To try it:

```bash
uv run python scripts/build_web.py && uv run python -m http.server 8600 --directory site
```

`.github/workflows/web.yml` builds and publishes it on every change to `main`. Publishing needs one
setting, once: in the repository, **Settings → Pages → Source: GitHub Actions**. Until then the workflow
only checks that the page builds.
