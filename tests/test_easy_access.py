"""One-click setup, the sample, the dashboard, SQL over all tables, pivot tables, suggested fixes and the platform layer."""
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from insightpilot import platform_support
from insightpilot.universal import Workspace, cleaning, quick_setup, sample_data
from insightpilot.universal.engine import Engine, Filter
from insightpilot.universal.metrics import Metric, load_metrics
from insightpilot.universal.sql_lab import SQLLab, column_types
from insightpilot.universal.ui_pivot import calculate
from insightpilot.universal.ui_sql import examples

ROOT = Path(__file__).parents[1]; APP = str(ROOT / 'app.py')
NAME = sample_data.NAME


@pytest.fixture
def shop(tmp_path):
    w = Workspace.create(tmp_path / 'w'); sample_data.write_sample(tmp_path / 'sample.csv')
    w.add_file(tmp_path / 'sample.csv', NAME, provenance={'origin': 'synthetic'})
    report = w.profile(NAME); proposal, day = quick_setup.propose(report, w.info(NAME))
    quick_setup.apply(w, NAME, report, {p['column']: p['use'] for p in proposal}, day)
    (tmp_path / 'managers.csv').write_text('region,manager,code\nNorth,Ann,007\nSouth,Bob,010\n'); w.add_file(tmp_path / 'managers.csv', 'managers')
    return w


@pytest.fixture
def raw(tmp_path): return pd.read_csv(sample_data.write_sample(tmp_path / 'raw.csv'), dtype={'order_id': str})


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path); monkeypatch.delenv('INSIGHTPILOT_UNIVERSAL_WORKSPACE', raising=False)
    monkeypatch.setenv('INSIGHTPILOT_WORKSPACE_ROOT', str(tmp_path / 'projects'))
    return ok(AppTest.from_file(APP, default_timeout=60).run())


def ok(app):
    assert not app.exception and not app.error, [e.value for e in [*app.exception, *app.error]]
    return app


def opened(app):
    """The app after pressing “Try with sample data”, with its workspace."""
    ok(app.button(key='home-sample').click().run())
    return app, Workspace(app.session_state['universal-directory'])


def page(app, name): return ok(app.radio(key='universal-page').set_value(name).run())


# ---------------- setup and sample ----------------
def test_sample_is_identical_every_time_and_labelled_synthetic(tmp_path, shop):
    first, second = (sample_data.write_sample(tmp_path / n).read_bytes() for n in ('a.csv', 'b.csv'))
    assert first == second and shop.info(NAME)['source']['origin'] == 'synthetic'


def test_setup_proposes_uses_from_values_and_stores_only_on_apply(tmp_path):
    path = tmp_path / 'd.csv'
    pd.DataFrame({'ref': [f'R{i:03}' for i in range(40)], 'day': ['2025-01-01', '2025-02-01'] * 20, 'amount': range(40), 'unit_price': [5.5, 6.5] * 10 + [7.5, 8.5] * 10,
                  'flag': [0, 1] * 20, 'team': ['A', 'B', 'C', 'D'] * 10, 'same': ['x'] * 40}).to_csv(path, index=False)
    w = Workspace.create(tmp_path / 'w'); w.add_file(path, 'd'); report = w.profile('d'); proposal, day = quick_setup.propose(report, w.info('d'))
    uses = {p['column']: p['use'] for p in proposal}
    assert uses == {'ref': quick_setup.IDENTIFIER, 'day': quick_setup.DATE, 'amount': quick_setup.ADD, 'unit_price': quick_setup.AVERAGE, 'flag': quick_setup.GROUP,
                    'team': quick_setup.GROUP, 'same': quick_setup.SKIP}
    assert day == 'day' and w.info('d')['roles'] == {} and quick_setup.needed(w.info('d'))
    chosen = quick_setup.apply(w, 'd', report, uses, day)
    assert chosen == {'measure': 'Total amount', 'date': 'day', 'group': 'team'} and not quick_setup.needed(w.info('d'))
    assert {m.name: m.formula for m in load_metrics(w, 'd')} == {'Total amount': 'sum("amount")', 'Average unit price': 'avg("unit_price")'}
    with pytest.raises(ValueError): quick_setup.apply(w, 'd', report, uses, 'team')


def test_setup_keeps_roles_and_units_given_by_hand(shop):
    info = shop.info(NAME); roles = info['roles'] | {'region': 'geography', 'revenue': 'revenue'}
    shop.approve_semantics(NAME, roles, 'One order', units={'revenue': 'EUR'}, date_purposes={'order_date': 'order placed'}, date_basis='order_date')
    report = shop.profile(NAME); proposal, day = quick_setup.propose(report, shop.info(NAME))
    quick_setup.apply(shop, NAME, report, {p['column']: p['use'] for p in proposal}, day)
    after = shop.info(NAME)
    assert after['roles']['region'] == 'geography' and after['roles']['revenue'] == 'revenue' and after['grain'] == 'One order'
    assert after['semantics']['units']['revenue'] == 'EUR' and after['semantics']['date_purposes']['order_date'] == 'order placed'


def test_sample_opens_a_dashboard_whose_numbers_match_the_file(app, raw):
    app, workspace = opened(app)
    assert app.radio(key='universal-page').value == 'Overview'
    shown = {m.label: m.value for m in app.metric}
    assert shown['Selected rows'] == f'{len(raw):,}' and shown['Top region'] == raw.groupby('region').revenue.sum().idxmax()
    text = ' '.join(m.value for m in app.markdown)
    assert f'{raw.groupby("region").revenue.sum().max() / raw.revenue.sum():.0%} of the total' in text
    monthly = raw.groupby(raw.order_date.str[:7]).revenue.sum()
    assert pd.Timestamp(monthly.idxmax()).strftime('%B %Y') in text
    # A filter on the page changes the numbers, and a chart saved from it records that filter.
    north = raw[raw.region == 'North']; box = next(m for m in app.multiselect if m.label == 'Region')
    ok(box.set_value(['North']).run())
    assert next(m.value for m in app.metric if m.label == 'Selected rows') == f'{len(north):,}'
    ok(next(b for b in app.button if b.label == 'Save chart to report').click().run())
    saved = next(iter(workspace.saved_objects('block').values()))
    assert saved['analysis']['filters'] == [{'column': 'region', 'operator': 'in', 'value': ['North']}]


def test_every_page_opens_with_the_sample(app):
    from insightpilot.universal.ui_workflow import PAGES
    app, _ = opened(app)
    for name in PAGES: page(app, name)


def test_nothing_is_saved_until_the_person_saves(app, tmp_path):
    from insightpilot.universal.workspace_labels import catalog
    app, _ = opened(app); page(app, 'BI Studio'); ok(app.button(key='bi-starter').click().run())
    assert catalog(tmp_path / 'projects') == []


# ---------------- SQL ----------------
def lab(workspace, filters=()):
    return SQLLab(Engine(workspace, NAME, filters), all_tables=True, types={t: column_types(workspace, t) for t in workspace.tables()})


def test_sql_sees_numbers_and_dates_and_keeps_codes_as_text(shop, raw):
    types = {t: column_types(shop, t) for t in shop.tables()}
    assert types[NAME] == {'order_date': 'DATE', 'quantity': 'BIGINT', 'unit_price': 'BIGINT', 'discount': 'DOUBLE', 'revenue': 'DOUBLE'}
    assert 'code' not in types['managers']                       # leading zeros
    assert lab(shop).execute(f'SELECT sum(revenue) FROM {NAME}')['rows'][0][0] == pytest.approx(raw.revenue.sum())
    row = lab(shop).execute(f'SELECT * FROM {NAME} LIMIT 1'); assert '_row_id' not in row['columns']


def test_sql_joins_any_project_table_and_respects_page_filters(shop, raw):
    query = f'SELECT m.manager, count(*) AS n FROM {NAME} s JOIN managers m ON s.region = m.region GROUP BY 1 ORDER BY 1'
    counts = raw.region.value_counts()
    assert lab(shop).execute(query)['rows'] == [('Ann', counts['North']), ('Bob', counts['South'])]
    assert lab(shop, [Filter('region', 'in', ('South',))]).execute(query)['rows'] == [('Bob', counts['South'])]
    with pytest.raises(ValueError): SQLLab(Engine(shop, NAME)).execute(query)       # the AI analyst's strict mode is unchanged


@pytest.mark.parametrize('query', ['DROP TABLE x', f'DELETE FROM {NAME}', "SELECT * FROM read_csv('/etc/passwd')", f"SELECT getenv('HOME') FROM {NAME}", 'SELECT * FROM _catalog',
                                   "COPY managers TO '/tmp/x.csv'", f'SELECT 1 FROM {NAME}; SELECT 2 FROM {NAME}', 'SELECT * FROM information_schema.tables', ''])
def test_sql_over_all_tables_stays_read_only_and_local(shop, query):
    with pytest.raises(ValueError): lab(shop).execute(query)


def test_sql_errors_say_what_is_wrong(shop):
    with pytest.raises(ValueError, match='"regon" not found[\\s\\S]*"region"'): lab(shop).execute(f'SELECT regon FROM {NAME}')
    with pytest.raises(ValueError, match='syntax error at or near "SELEC"'): lab(shop).execute('SELEC 1')


def test_every_ready_made_query_runs(shop):
    active = lab(shop); samples = examples(active.engine, active.types, ['region', 'product'])
    assert len(samples) >= 9
    for title, query in samples.items(): assert active.execute(query, size=50)['rows'] or title == 'Find repeated values', title


def test_sql_page_runs_saves_and_creates_a_dataset(app, raw):
    app, workspace = opened(app); page(app, 'SQL Lab')
    app.toggle(key='sql-plain-mode').set_value(True).run()
    box = next(t for t in app.text_area if t.label == 'SQL query'); ok(box.set_value(f'SELECT region, sum(revenue) AS total FROM {NAME} GROUP BY 1 ORDER BY 2 DESC').run())
    ok(app.button(key='sql-run').click().run())
    result = next(d.value for d in app.dataframe if list(d.value.columns) == ['region', 'total'])
    expected = raw.groupby('region').revenue.sum().sort_values(ascending=False)
    assert result.region.tolist() == expected.index.tolist() and result.total.tolist() == pytest.approx(expected.tolist())
    ok(app.text_input(key='sql-save-name').set_value('By region').run()); ok(app.button(key='sql-save-query').click().run()); ok(app.button(key='sql-save-dataset').click().run())
    assert 'By region' in workspace.saved_objects('query') and workspace.info('by_region')['rows'] == 4 and workspace.info('by_region')['source']['origin'] == 'synthetic'


def test_typed_sql_survives_leaving_the_page_and_an_example_replaces_it(app):
    app, _ = opened(app); page(app, 'SQL Lab'); box = lambda: next(t for t in app.text_area if t.label == 'SQL query')
    app.toggle(key='sql-plain-mode').set_value(True).run(); mine = f'SELECT count(*) AS mine FROM {NAME}'
    ok(box().set_value(mine).run()); page(app, 'Overview'); page(app, 'SQL Lab')
    app.toggle(key='sql-plain-mode').set_value(True).run(); assert box().value == mine
    picker = next(b for b in app.selectbox if b.label == 'Start from an example'); ok(picker.select_index(0).run())
    assert box().value != mine and 'SELECT' in box().value.upper()


# ---------------- pivot, filters, BI ----------------
def test_pivot_totals_are_recomputed_from_rows(shop, raw):
    average = next(m for m in load_metrics(shop, NAME) if m.name == 'Average unit price')
    table, _ = calculate(Engine(shop, NAME), average, 'region', 'product')
    assert table.loc['Total', 'Total'] == pytest.approx(raw.unit_price.mean())
    assert table.loc['North', 'Total'] == pytest.approx(raw[raw.region == 'North'].unit_price.mean())
    rows, _ = calculate(Engine(shop, NAME), Metric('Records'), 'channel', 'Quarter')
    assert rows.loc['Online', '2024-Q1'] == len(raw[(raw.channel == 'Online') & raw.order_date.between('2024-01-01', '2024-03-31')])
    with pytest.raises(ValueError, match='Choose fields'): calculate(Engine(shop, NAME), Metric('Records'), 'order_id')


def test_in_filter_matches_values_and_missing(tmp_path):
    (tmp_path / 'm.csv').write_text('g,v\nA,1\nB,2\n,3\n'); w = Workspace.create(tmp_path / 'w'); w.add_file(tmp_path / 'm.csv', 'm')
    assert Engine(w, 'm', [Filter('g', 'in', ('A', None))]).count() == 2 and Engine(w, 'm', [Filter('g', 'in', ("A' OR 1=1",))]).count() == 0
    with pytest.raises(ValueError): Engine(w, 'm', [Filter('g', 'in', ())])


def test_starter_report_values_match_the_file(app, raw):
    app, workspace = opened(app); page(app, 'BI Studio'); ok(app.button(key='bi-starter').click().run())
    assert next(m.value for m in app.metric if m.label == 'Rows') == f'{len(raw):,}'
    state = workspace.saved_objects('layout')['bi.model:' + NAME]
    assert [v['type'] for v in state['pages']['Overview']['visuals']][-4:] == ['Line', 'Bar', 'Donut', 'Matrix'] and len(app.get('plotly_chart')) == 3
    assert any('SAMEPERIODLASTYEAR' in m['expression'] for m in state['measures'])


# ---------------- suggested fixes ----------------
def test_suggested_fixes_are_applied_once_and_can_be_undone(tmp_path):
    from insightpilot.universal.auto.ingest import prepare_file
    prepared, report = prepare_file(ROOT / 'tests/fixtures/ENGINE-09-messy.csv', tmp_path)
    w = Workspace.create(tmp_path / 'w'); w.add_file(prepared, 'm', delimiter=report['delimiter']); before = w.info('m')['current']
    fixes, decisions = cleaning.suggest(w, 'm')
    assert {'cena', 'kwota', 'rabat', 'data', 'aktywny'} == {f['column'] for f in fixes} and any(d[0] == 'termin' for d in decisions)
    assert w.info('m')['current'] == before                       # looking changes nothing
    version = cleaning.apply(w, 'm', [f['step'] for f in fixes])
    assert version['errors'] == 0 and w.info('m')['rows'] == 600
    types = {c['column']: c['inferred_type'] for c in w.profile('m')['columns']}
    assert types['kwota'] == 'numeric' and types['data'] == 'date'
    w.activate('m', before); assert w.info('m')['current'] == before


def test_cleaning_keeps_confirmed_meaning_but_renaming_does_not(shop):
    cleaning.transform(shop, NAME, {'kind': 'trim', 'column': 'region'})
    info = shop.info(NAME); assert info['semantics']['reviewed'] and info['semantics']['date_basis'] == 'order_date' and info['analysis_defaults']['version'] == info['current']
    cleaning.transform(shop, NAME, {'kind': 'rename', 'column': 'region', 'new_name': 'area'})
    assert not shop.info(NAME)['semantics'].get('reviewed')


def test_setup_choices_follow_the_fixed_version(tmp_path, monkeypatch):
    """After fixes turn text into dates and numbers, the setup must offer them instead of its earlier empty choices."""
    from insightpilot.universal.auto.ingest import prepare_file
    from insightpilot.universal.projects import ProjectSession
    monkeypatch.chdir(tmp_path); root = tmp_path / 'projects'; session = ProjectSession.start(root)
    monkeypatch.setenv('INSIGHTPILOT_WORKSPACE_ROOT', str(root)); monkeypatch.setenv('INSIGHTPILOT_UNIVERSAL_WORKSPACE', str(session.directory))
    prepared, report = prepare_file(ROOT / 'tests/fixtures/ENGINE-09-messy.csv', tmp_path); session.workspace.add_file(prepared, 'm', delimiter=report['delimiter'])
    app = ok(AppTest.from_file(APP, default_timeout=60).run()); page(app, 'Data Hub')
    ok(next(r for r in app.radio if r.label == 'Data Hub view').set_value('Dataset library').run())
    pick = lambda label: next(s for s in app.selectbox if s.label == label).value
    assert pick('Date for trends') is None
    ok(next(b for b in app.button if b.label.startswith('Apply ')).click().run())
    assert pick('Date for trends') == 'data' and pick('Main number').startswith('Total ')
    ok(next(b for b in app.button if b.label == 'Confirm and open dashboard').click().run())
    assert app.radio(key='universal-page').value == 'Overview' and session.workspace.info('m')['semantics']['date_basis'] == 'data'


# ---------------- where the app runs ----------------
def test_platform_layer_works_without_threads_or_file_locks(monkeypatch, tmp_path, shop):
    monkeypatch.setattr(platform_support, 'IN_BROWSER', True); monkeypatch.setattr(platform_support.threading, 'Timer', lambda *a: pytest.fail('A browser cannot start threads'))
    with (tmp_path / 'lock').open('a') as stream, platform_support.file_lock(stream): pass
    assert Engine(shop, NAME).count() == 5000


def test_slow_queries_are_still_interrupted_on_a_computer():
    import time
    class Connection:
        stopped = False
        def interrupt(self): self.stopped = True
    connection = Connection()
    with platform_support.interrupt_after(.05, connection): time.sleep(.3)
    assert connection.stopped


def test_mac_app_points_at_this_project_and_never_replaces_another_app(tmp_path):
    import importlib.util
    import plistlib
    import subprocess
    spec = importlib.util.spec_from_file_location('install_mac_app', ROOT / 'scripts/install_mac_app.py'); module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    app = module.install(tmp_path, project=tmp_path / "Ali's project", draw_icon=False); script = app / 'Contents/MacOS/InsightPilot'
    subprocess.run(['/bin/bash', '-n', str(script)], check=True)
    line = next(l for l in script.read_text().splitlines() if l.startswith('PROJECT='))
    assert subprocess.run(['/bin/bash', '-c', line + '; printf %s "$PROJECT"'], capture_output=True, text=True).stdout == str(tmp_path / "Ali's project")
    assert plistlib.loads((app / 'Contents/Info.plist').read_bytes())['CFBundleExecutable'] == 'InsightPilot'
    assert module.install(tmp_path, draw_icon=False) == app                     # its own app is updated
    (app / 'Contents/Info.plist').write_bytes(plistlib.dumps({'CFBundleIdentifier': 'com.other.app'}))
    with pytest.raises(SystemExit): module.install(tmp_path, draw_icon=False)
    assert script.exists()


def test_browser_edition_contains_the_app_and_pinned_libraries(tmp_path):
    import importlib.util
    import zipfile
    spec = importlib.util.spec_from_file_location('build_web', ROOT / 'scripts/build_web.py'); module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    folder = module.build(tmp_path / 'site'); html = (folder / 'index.html').read_text(); names = zipfile.ZipFile(folder / 'app.zip').namelist()
    assert 'web_app.py' in names and 'insightpilot/universal/ui.py' in names and not any('__pycache__' in n or 'data/' in n or n.endswith(('.duckdb', '.csv')) for n in names)
    assert '__STLITE__' not in html and f'@{module.STLITE}/' in html and 'plotly==' in html
