"""SQL page: every dataset in the project, ready-made examples, results as table or chart, and saving."""
import re

import plotly.express as px
import streamlit as st

from ..datasets import quote as always_quote
from ..platform_support import IN_BROWSER
from . import visuals
from .engine import frame_of
from .palette import is_dark
from .report import configuration, csv_export, excel_export, replay
from .sql_lab import SQLLab, column_types

ICONS = {'BIGINT': '№', 'DOUBLE': '№', 'DATE': '◷', 'TIMESTAMP': '◷'}
HISTORY = 15


@st.cache_data(max_entries=64, show_spinner=False)
def types_of(directory, table, version):
    from .store import Workspace
    return column_types(Workspace(directory), table)


def open_lab(engine):
    workspace = engine.workspace
    return SQLLab(engine, all_tables=True, types={name: types_of(str(workspace.directory), name, info['current']) for name, info in workspace.tables().items()})


@st.cache_resource(show_spinner=False)
def keywords():
    import duckdb
    with duckdb.connect() as con: return {row[0] for row in con.execute("SELECT keyword_name FROM duckdb_keywords() WHERE keyword_category<>'unreserved'").fetchall()}


def quote(name):
    """A column or table name as people write it: quoted only when SQL needs the quotes."""
    return name if re.fullmatch('[a-z_][a-z0-9_]*', name) and name not in keywords() else always_quote(name)


def examples(engine, types, groups=()):
    """{title: SQL} written for this dataset's own columns."""
    table = quote(engine.table); columns = engine.info['columns']; roles = engine.info['roles']; known = types.get(engine.table, {})
    numbers = [c for c in columns if known.get(c) in ('BIGINT', 'DOUBLE') and roles.get(c) != 'identifier']
    number = next((c for c in numbers if engine_measure(engine) and c in engine_measure(engine)), numbers[-1] if numbers else None)
    day = engine.context.date_basis if known.get(engine.context.date_basis) in ('DATE', 'TIMESTAMP') else next((c for c in columns if known.get(c) in ('DATE', 'TIMESTAMP')), None)
    options = [c for c in ([engine.context.comparison] if engine.context.comparison else []) + list(groups) if c]
    group = options[0] if options else next((c for c in columns if c not in known), None); second = next((c for c in options if c != group), None)
    items = {'See the first rows': f'SELECT *\nFROM {table}\nLIMIT 100'}
    total = f'round(sum({quote(number)}), 2)' if number else 'count(*)'; name = quote('total_' + number) if number else 'row_count'
    if group:
        items['Totals by group'] = f'SELECT {quote(group)},\n       {total} AS {name}' + (',\n       count(*) AS row_count' if number else '') + f'\nFROM {table}\nGROUP BY {quote(group)}\nORDER BY 2 DESC'
        items['Share of the total'] = f'SELECT {quote(group)},\n       {total} AS {name},\n       round(100.0 * {total} / sum({total}) OVER (), 1) AS percent\nFROM {table}\nGROUP BY {quote(group)}\nORDER BY 2 DESC'
    if day:
        items['Totals by month'] = f"SELECT date_trunc('month', {quote(day)}) AS month,\n       {total} AS {name}\nFROM {table}\nGROUP BY 1\nORDER BY 1"
        items['Running total by month'] = f"WITH monthly AS (\n  SELECT date_trunc('month', {quote(day)}) AS month, {total} AS value\n  FROM {table}\n  GROUP BY 1\n)\nSELECT month, value, sum(value) OVER (ORDER BY month) AS running_total\nFROM monthly\nORDER BY month"
        items['Change from the month before'] = f"WITH monthly AS (\n  SELECT date_trunc('month', {quote(day)}) AS month, {total} AS value\n  FROM {table}\n  GROUP BY 1\n)\nSELECT month, value,\n       round(100.0 * (value / lag(value) OVER (ORDER BY month) - 1), 1) AS change_percent\nFROM monthly\nORDER BY month"
    if group and number: items['Top 3 rows in each group'] = f'SELECT *\nFROM {table}\nQUALIFY row_number() OVER (PARTITION BY {quote(group)} ORDER BY {quote(number)} DESC) <= 3\nORDER BY {quote(group)}, {quote(number)} DESC'
    if group and second: items['Compare two groups'] = f'SELECT {quote(group)}, {quote(second)},\n       {total} AS {name}\nFROM {table}\nGROUP BY 1, 2\nORDER BY 1, 3 DESC'
    others = [t for t in engine.workspace.tables() if t != engine.table]
    for other in others:
        shared = [c for c in columns if c in engine.workspace.columns(other)]
        if shared: items[f'Join with {other}'] = f'SELECT a.*, b.*\nFROM {table} a\nLEFT JOIN {quote(other)} b ON a.{quote(shared[0])} = b.{quote(shared[0])}\nLIMIT 100'; break
    items['Find repeated values'] = f'SELECT {quote(group or columns[0])}, count(*) AS times\nFROM {table}\nGROUP BY 1\nHAVING count(*) > 1\nORDER BY 2 DESC\nLIMIT 100'
    return items


def engine_measure(engine):
    active = st.session_state.get('_active-analysis')
    return active[1].formula if active else ''


def sql_page(engine, metric, scope, draw, evidence, dimensions=()):
    lab = open_lab(engine); workspace = engine.workspace; tag = engine.table; key = 'sql-text-' + tag
    samples = examples(engine, lab.types, dimensions); first = samples.get('Totals by group') or next(iter(samples.values()))
    st.session_state.setdefault(key, first)
    side, main = st.columns([1, 3], gap='medium')
    with side:
        st.markdown('**Tables**')
        for name, info in workspace.tables().items():
            with st.expander(f'{name} · {info["rows"]:,} rows', expanded=name == engine.table):
                known = lab.types.get(name, {})
                st.markdown('\n'.join(f'<div class="ip-col"><span>{ICONS.get(known.get(c), "T")}</span>{html(c)}</div>' for c in info['columns']), unsafe_allow_html=True)
        st.caption('№ number · ◷ date · T text')
        saved = workspace.saved_objects('query')
        if saved:
            st.markdown('**Saved queries**')
            name = st.selectbox('Saved query', [None] + list(saved), format_func=lambda v: 'Open a saved query' if v is None else v, label_visibility='collapsed', key='sql-saved')
            if name and st.button('Open', width='stretch', key='sql-open'): put(key, saved[name]['sql'])
        history = st.session_state.get('sql-history', [])
        if history:
            with st.expander('Recent queries'):
                for index, text in enumerate(history):
                    if st.button(' '.join(text.split())[:60], key=f'sql-history-{index}', width='stretch', help=text[:600]): put(key, text)
    with main:
        pick = 'sql-example-' + tag + '-' + str(st.session_state.get(key + '-epoch', 0))
        st.selectbox('Start from an example', list(samples), index=None, placeholder='Choose a ready-made query', key=pick,
                     on_change=lambda: put(key, samples.get(st.session_state.get(pick)), rerun=False))
        query = editor(key)
        run, explain, note = st.columns([1, 1, 2], vertical_alignment='center')
        clicked = run.button('Run query', type='primary', width='stretch', key='sql-run')
        plan = explain.button('Show plan', width='stretch', key='sql-explain', help='How DuckDB will run this query.')
        note.caption('Read-only: a query can never change your data. The filters in the left panel apply to ' + engine.table + '.')
        if plan:
            try: st.code('\n'.join(str(r[-1]) for r in lab.execute(query, explain=True)['rows']))
            except ValueError as exc: st.error(str(exc))
        if clicked:
            try:
                item = lab.execute(query, size=5000); st.session_state['sql-result-' + tag] = item
                st.session_state['sql-history'] = [query] + [q for q in st.session_state.get('sql-history', []) if q != query][:HISTORY - 1]
            except ValueError as exc: st.session_state.pop('sql-result-' + tag, None); st.error(str(exc))
        result = st.session_state.get('sql-result-' + tag)
        if result: show_result(engine, lab, metric, result, query, tag, scope, draw, evidence)
        else: st.caption('Press **Run query** to see results here.')


def html(text):
    from html import escape
    return escape(str(text))


def put(key, text, rerun=True):
    if not text: return
    st.session_state.pop(key + '-draft', None); st.session_state[key] = text; st.session_state[key + '-epoch'] = st.session_state.get(key + '-epoch', 0) + 1
    if rerun: st.rerun()


def editor(key):
    """Highlighted editor; the plain box is there for screen readers and for browsers that block components."""
    # The draft outlives the editor, so leaving the page, switching editors or a redraw never loses typed text.
    epoch = str(st.session_state.get(key + '-epoch', 0)); draft = key + '-draft'
    start = st.session_state.get(key + '-ace-' + epoch) or st.session_state.get(draft, st.session_state[key]); plain = IN_BROWSER or st.session_state.get('sql-plain-mode', False)
    if plain:
        st.session_state.setdefault(key + '-plain-' + epoch, start)
        with st.container(key='sql-box'): text = st.text_area('SQL query', height=230, key=key + '-plain-' + epoch)
    else:
        from streamlit_ace import st_ace
        text = st_ace(value=start, language='sql', theme='tomorrow_night' if is_dark() else 'tomorrow', font_size=15, tab_size=2, wrap=True, min_lines=10, max_lines=26,
                        auto_update=True, key=key + '-ace-' + epoch)
    st.session_state[draft] = text
    if not IN_BROWSER: st.toggle('Plain text box', key='sql-plain-mode', help='Use a simple text box instead of the coloured editor.')
    return text


def show_result(engine, lab, metric, result, query, tag, scope, draw, evidence):
    data = frame_of(result)
    if result.get('user_sql') != query.strip().removesuffix(';'): st.warning('You changed the query after running it. Press **Run query** to update the result.')
    more = ' The first 5,000 are shown; add a LIMIT or a filter to see others.' if result['truncated'] else ''
    st.markdown(f'**{len(data):,} rows** · {len(data.columns)} columns · {result["elapsed_seconds"]:.2f} s.{more}')
    if ' join ' in ' ' + ' '.join(query.lower().split()) + ' ': st.caption('This query joins tables. If a key appears more than once in the second table, rows of the first one repeat, and totals grow.')
    table, chart, save = st.tabs(['Table', 'Chart', 'Save & export'])
    shown = data.copy()
    for c in shown.select_dtypes(include='datetime').columns:      # month starts read better as dates
        if (shown[c].dropna() == shown[c].dropna().dt.normalize()).all(): shown[c] = shown[c].dt.date
    with table: st.dataframe(shown, hide_index=True, width='stretch', height=min(460, 38 + 35 * max(1, len(data))))
    with chart: result_chart(data, result, tag, scope, draw)
    with save:
        a, b = st.columns(2)
        a.download_button('Download CSV', csv_export(result), file_name='query-results.csv', mime='text/csv', on_click='ignore', width='stretch', key='sql-csv')
        b.download_button('Download Excel', excel_export(result), file_name='query-results.xlsx', on_click='ignore', width='stretch', key='sql-xlsx')
        name = st.text_input('Name', placeholder='Monthly revenue', key='sql-save-name')
        x, y, z = st.columns(3)
        if x.button('Save query', width='stretch', key='sql-save-query', disabled=not name.strip()): lab.save(name.strip(), result['user_sql'], metric); st.success('Query saved.')
        if y.button('Add result to report', width='stretch', key='sql-save-block', disabled=not name.strip()):
            engine.workspace.save_object('block', name.strip(), {'analysis': configuration(engine, metric), 'evidence': result}); st.success('Added to **Reports**.')
        if z.button('Save as new dataset', width='stretch', key='sql-save-dataset', disabled=not name.strip() or result['truncated'], help='Turns this result into a table you can analyse like any other.'):
            save_dataset(engine, data, result, name.strip())
        with st.expander('How this was calculated'): evidence(result, key='sql-result', framed=False)


def result_chart(data, result, tag, scope, draw):
    numbers = list(data.select_dtypes(include='number').columns)
    if not len(data) or not numbers or len(data.columns) < 2: st.info('A chart needs at least two columns, one of them a number.'); return
    a, b, c, d = st.columns(4)
    other = [x for x in data.columns if x not in numbers]
    x = a.selectbox('Across', list(data.columns), index=list(data.columns).index((other or list(data.columns))[0]), key='sql-x-' + tag)
    ys = [n for n in numbers if n != x] or numbers
    y = b.selectbox('Value', ys, index=len(ys) - 1, key='sql-y-' + tag)
    dated = 'date' in str(data[x].dtype) or x in ('month', 'period', 'day', 'week', 'year')
    kinds = ['Bar', 'Line', 'Area', 'Scatter', 'Pie']; kind = c.selectbox('Chart', kinds, index=1 if dated else 0, key='sql-kind-' + tag)
    split = d.selectbox('Colour', [None] + [o for o in other if o != x], format_func=lambda v: 'None' if v is None else v, key='sql-colour-' + tag)
    if kind == 'Pie': figure = px.pie(data.head(12), names=x, values=y, hole=.55, color_discrete_sequence=visuals.COLORS)
    else: figure = {'Bar': px.bar, 'Line': px.line, 'Area': px.area, 'Scatter': px.scatter}[kind](data, x=x, y=y, color=split, color_discrete_sequence=visuals.COLORS)
    draw(visuals.style(figure, f'{y} by {x}', None if kind == 'Pie' else x, None if kind == 'Pie' else y), 'sql-chart-' + scope, result=result)


def save_dataset(engine, data, result, name):
    import uuid
    workspace = engine.workspace; table = re.sub(r'\W+', '_', name).strip('_').lower() or 'query_result'
    if not table[0].isalpha(): table = 'table_' + table
    if table in workspace.tables(): st.warning(f'A dataset called {table} already exists. Choose another name.'); return
    if data.columns.duplicated().any(): st.warning('Two columns have the same name. Rename one with AS, run the query again, then save it.'); return
    from .ui_setup import incoming
    path = incoming(workspace) / (uuid.uuid4().hex + '.csv'); data.to_csv(path, index=False)
    try: workspace.add_file(path, table, provenance={'filename': name + ' (SQL result)', 'origin': 'synthetic' if engine.info['source']['origin'] == 'synthetic' else 'derived', 'sql': result['user_sql'],
                                                     'source_version': engine.info['current']})
    finally: path.unlink(missing_ok=True)
    st.success(f'Saved as **{table}**. Choose it under Dataset in the left panel.')
