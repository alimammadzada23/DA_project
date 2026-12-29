"""Getting started: drop a file, load the sample, and confirm how each field is used."""
from pathlib import Path
import uuid

import pandas as pd
import streamlit as st

from . import quick_setup

UPLOAD_TYPES = ['csv', 'tsv', 'xlsx', 'parquet', 'json', 'jsonl', 'ndjson']
DETECT_MAXIMUM_BYTES = 200 * 1024 ** 2


def incoming(workspace):
    folder = workspace.directory / 'incoming'; folder.mkdir(exist_ok=True)
    return folder


def _finish(workspace, name):
    """Open the new dataset with its setup card."""
    from .ui_workflow import go
    st.session_state['ux-last-import-' + str(workspace.directory)] = name
    st.session_state['ux-data-mode-pending-' + str(workspace.directory)] = 'Dataset library'
    st.session_state['ux-library-select-' + str(workspace.directory)] = name
    st.session_state['pending-view-layout'] = {'page': 'Data Hub', 'presets': {}}
    st.session_state['ux-pending-table'] = name
    st.rerun()


def quick_upload(workspace, key):
    """One drop area: the file is read, checked and imported without further questions."""
    from .ui_data import _available_name, _detection_message, _import_detected
    file = st.file_uploader('Drop a data file here, or browse', type=UPLOAD_TYPES, key=key, help='CSV, Excel, Parquet or JSON. Your file is copied; the original is not changed.')
    if file is None: return
    done = st.session_state.setdefault('ux-quick-imported', set())
    if file.file_id in done: return
    suffix = Path(file.name).suffix.lower(); path = incoming(workspace) / (uuid.uuid4().hex + suffix); path.write_bytes(file.getvalue())
    name = _available_name(workspace, Path(file.name).stem); provenance = {'filename': file.name, 'origin': 'user_upload'}; notes = []
    try:
        with st.spinner(f'Reading {file.name}…'):
            if suffix in ('.csv', '.tsv') and path.stat().st_size <= DETECT_MAXIMUM_BYTES:
                info, report = _import_detected(workspace, path, name, None, None, provenance, label=file.name)
                if report['encoding'] not in ('utf-8', 'utf-8-sig') or report['skipped_rows'] or report['delimiter'] not in (',', '\t'): notes.append(('info', _detection_message(report)))
            else: info = workspace.add_file(path, name, provenance=provenance)
    except Exception as exc:
        st.error(f'{file.name} could not be opened: {exc}'); st.caption('Try **Add data**, where you can choose the separator, the sheet or the column names yourself.'); return
    finally: path.unlink(missing_ok=True)
    done.add(file.file_id)
    st.session_state['universal-import-messages-' + str(workspace.directory)] = [('success', f'{file.name}: {info["rows"]:,} rows and {len(info["columns"])} columns imported.'), *notes,
        *[('warning', w) for w in info.get('import_warnings', [])]]
    _finish(workspace, name)


def load_sample(workspace):
    from .sample_data import NAME, write_sample
    from .ui_data import _available_name
    if NAME not in workspace.tables():
        path = incoming(workspace) / 'sample_orders.csv'
        try:
            write_sample(path)
            workspace.add_file(path, NAME, provenance={'filename': 'sample_orders.csv', 'origin': 'synthetic'})
        finally: path.unlink(missing_ok=True)
        report = workspace.profile(NAME); proposal, date = quick_setup.propose(report, workspace.info(NAME))
        quick_setup.apply(workspace, NAME, report, {p['column']: p['use'] for p in proposal}, date)
    from .ui_workflow import go
    go('Overview', table=NAME)


def setup_card(workspace, table, report):
    """The proposed use of every field in one editable table, confirmed with one button."""
    info = workspace.info(table); proposal, date = quick_setup.propose(report, info)
    first = quick_setup.needed(info); state = f'{table}-{info["current"][-8:]}'      # a new version starts with fresh choices
    with st.container(border=True, key='setup-card'):
        st.subheader('Is this right?' if first else 'How each field is used')
        st.write('InsightPilot looked at every value and suggests how to use each column. Change anything that is wrong, then confirm.')
        frame = pd.DataFrame(proposal)
        edited = st.data_editor(frame, hide_index=True, width='stretch', height=min(460, 38 + 35 * len(frame)), key='setup-' + state,
            disabled=['column', 'why'], column_config={'column': 'Column', 'why': 'Why',
                'use': st.column_config.SelectboxColumn('Use it as', options=quick_setup.USES, required=True)})
        uses = dict(zip(edited.column, edited.use)); dates = [c for c, use in uses.items() if use == quick_setup.DATE]
        numbers = [quick_setup.measure_name(c, use) for c, use in uses.items() if use in (quick_setup.ADD, quick_setup.AVERAGE)]
        left, right, button = st.columns([1, 1, 1], vertical_alignment='bottom')
        current = info.get('semantics', {}).get('date_basis') or date
        main_date = left.selectbox('Date for trends', [None] + dates, index=1 + dates.index(current) if current in dates else (1 if dates else 0),
            format_func=lambda v: 'No date' if v is None else v, key=f'setup-date-{state}-{bool(dates)}')
        additive = [c for c, use in uses.items() if use == quick_setup.ADD]
        best = quick_setup.measure_name(quick_setup.best_measure(report, additive), quick_setup.ADD) if additive else None
        options = numbers + ['Records']
        measure = right.selectbox('Main number', options, index=options.index(best) if best in options else 0,
            format_func=lambda v: 'Number of rows' if v == 'Records' else v, key=f'setup-measure-{state}-{bool(numbers)}')
        if button.button('Confirm and open dashboard' if first else 'Save changes to fields', type='primary', width='stretch', key=f'setup-apply-{table}'):
            quick_setup.apply(workspace, table, report, uses, main_date, measure)
            from .ui_workflow import go
            go('Overview', table=table)
        st.caption('“Add up” totals a number, such as revenue. “Average” is for prices, rates and scores. You can come back and change this any time in **Check & clean**.')
