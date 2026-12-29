"""Streamlit data management; analytical implementation lives in independent services."""
import json
import csv
import io
from pathlib import Path
import re
import uuid

import pandas as pd
import streamlit as st

from ..platform_support import IN_BROWSER
from .excel_stream import ALL_SHEETS, sheet_names
from .disk_space import size_text
from .file_readers import parse_column_names, scan_source
from .connectors import database_tables, import_api, import_database, import_postgres
from .metrics import Metric, save_metric
from .profile import safe_role_suggestions
from .relationships import inspect_relationship, join_preview, load_relationships, save_relationship, suggest_relationships

# Column order published by HM Land Registry for its header-less Price Paid CSV files.
LAND_REGISTRY_COLUMNS=('transaction_id,price,transfer_date,postcode,property_type,new_build,duration,paon,saon,'
                       'street,locality,town,district,county,ppd_category,record_status')
RELATIONSHIP_CHECK_MAX_ROWS=5_000_000
JOIN_PREVIEW_MAX_ROWS=200_000_000
ROLES=['unassigned','date','identifier','customer','product','transaction','revenue','expense','quantity',
       'price','geography','company','category','status','duration','text','measure']


def data_hub(workspace,active_table=None,profile=None):
    from .ui_workflow import dataset_overview
    message_key='universal-import-messages-'+str(workspace.directory)
    for level,message in st.session_state.pop(message_key,[]):getattr(st,level)(message)
    mode_key='ux-data-mode-'+str(workspace.directory)
    pending=st.session_state.pop('ux-data-mode-pending-'+str(workspace.directory),None)
    if pending:st.session_state[mode_key]=pending
    mode=st.radio('Data Hub view',['Upload datasets','Dataset library'],horizontal=True,key=mode_key,label_visibility='collapsed',
        format_func={'Upload datasets':'Add new data','Dataset library':'Datasets in this project'}.get)
    if mode=='Upload datasets':
        _import_datasets(workspace,message_key)
        return
    tables=workspace.tables()
    if not tables:
        st.info('No datasets imported yet. Choose Upload datasets to add your first source.')
        return
    recent=st.session_state.get('ux-last-import-'+str(workspace.directory))
    names=list(tables);preferred=recent if recent in names else active_table if active_table in names else names[0]
    inspect=st.selectbox('Inspect a dataset',names,index=names.index(preferred),format_func=lambda name:tables[name]['source'].get('filename',name)+' · '+name) if len(names)>1 else names[0]
    dataset_overview(workspace,inspect,profile if inspect==active_table else None,new=inspect==recent)
    with st.expander('All datasets and how they relate'):
        st.subheader('Table catalog')
        st.dataframe(pd.DataFrame([{'table':k,'rows':v['rows'],'fields':len(v['columns']),
            'source':v['source']['origin'],'grain':v['grain'],'versions':len(v['versions']),'original file':v['source']['filename'],'imported at':v['created_at']} for k,v in tables.items()]),hide_index=True,width='stretch')
        if len(tables)>=2:relationship_editor(workspace)


def _sheet_picker(source,label,key):
    """Sheet choice for one workbook. Single-sheet workbooks need no question."""
    try:names=sheet_names(source)
    except ValueError as exc:
        st.warning(f'{label}: {exc}')
        return 0
    if len(names)<2:return 0
    return st.selectbox(f'Sheet to import from {label}',[*names,ALL_SHEETS],key=key,
        format_func=lambda value:f'All {len(names)} sheets into one table (adds a "sheet" column)' if value==ALL_SHEETS else value)


def _header_options(key):
    """Column names for header-less delimited files: None means the file has a header row."""
    if not st.checkbox('These CSV/TSV files have no header row',key=key+'-no-header'):return None
    text=st.text_area('Column names, separated by commas',key=key+'-column-names')
    st.caption('For UK Land Registry Price Paid files, copy these names:')
    st.code(LAND_REGISTRY_COLUMNS,language=None)
    return parse_column_names(text) if text.strip() else []


def _delimited_preview(data,label,separator,names):
    from .import_preview import parsing_preview
    try:
        preview=parsing_preview(data,separator)
        st.caption(label+' · UTF-8 · selected separator '+repr(separator)+' · '+str(preview['field_count'])+' fields detected. ISO dates recognized; ambiguous dates need explicit conversion.')
        if preview['warning']:st.warning(preview['warning'])
        if names and len(names)==preview['field_count']:
            frame=pd.DataFrame([preview['columns'],*preview['rows']],columns=names)
        else:
            if names:st.warning(f'{len(names)} column names were given, but the file has {preview["field_count"]} fields.')
            frame=pd.DataFrame(preview['rows'],columns=None if names is not None else preview['columns'])
        st.dataframe(frame,hide_index=True,width='stretch')
    except (UnicodeDecodeError,ValueError,csv.Error):st.warning('Preview could not parse these bytes as UTF-8 delimited text. Import checks the complete source and retains rejected bytes.')


def _available_name(workspace,stem):
    name=re.sub(r'[^A-Za-z0-9_]+','_',stem).strip('_')[:50] or 'dataset'
    if not name[0].isalpha(): name='table_'+name
    base=name; index=2
    while name in workspace.tables(): name=base+'_'+str(index); index+=1
    return name


DETECT_LABEL='Detect encoding, separator and title rows above the table'
DETECT_HELP=('For CSV files that are not plain UTF-8 or that start with a title or notes. The file is read as UTF-8, cp1250 or cp1252 '
             '(reported), the separator is chosen by the most consistent field count unless you picked one, and rows above the table are left '
             'out (listed). Your original file is not changed; values are imported as text and reviewed later.')


def _import_detected(workspace,path,name,delimiter,names,provenance,label=None):
    """Import a UTF-8 copy without leading non-table rows; the detection report is kept in the table's provenance."""
    from .auto.ingest import prepare_file
    folder=workspace.directory/'incoming'; folder.mkdir(exist_ok=True)
    prepared,report=prepare_file(path,folder,delimiter)
    try:
        info=workspace.add_file(prepared,name,delimiter=report['delimiter'],column_names=names,
                                provenance={**provenance,'filename':provenance.get('filename',label or Path(path).name),'format_detection':report})
    finally:
        prepared.unlink(missing_ok=True)
    return info,report


def _detection_message(report):
    separator={'\t':'tab',',':'comma',';':'semicolon','|':'pipe'}.get(report['delimiter'],repr(report['delimiter']))
    text=f'Read as {report["encoding"]} ({report["encoding_reason"]}); separator: {separator}.'
    if report['skipped_rows']:
        text+=f' {report["skipped_rows"]} row(s) above the table were left out: '+' | '.join(repr(r) for r in report['skipped_preview'])+'.'
    return text


def _import_from_path(workspace,message_key):
    key=message_key+'-path'
    st.caption('Import by path, with no browser upload or 1 GB limit. A folder with several files of the same structure becomes one table with a source_file column. Files are copied into the project, so your originals are not changed.')
    location=st.text_input('File or folder path',key=key,placeholder='~/Downloads/online_retail_II.xlsx')
    if not location.strip():return
    try:found=scan_source(location)
    except (ValueError,OSError) as exc:
        st.warning(str(exc));return
    kinds=sorted({path.suffix.lower() for path in found})
    if len(kinds)>1:
        kind=st.selectbox('This folder has several file types. Import',kinds,key=key+'-kind')
        found=[path for path in found if path.suffix.lower()==kind]
    suffix=found[0].suffix.lower()
    if suffix=='.xlsx' and len(found)>1:
        st.warning('Excel workbooks import one at a time. Enter the path of one workbook.');return
    total=sum(path.stat().st_size for path in found)
    st.write(f'**{len(found):,} file{"s" if len(found)>1 else ""}** · {size_text(total)}')
    if len(found)>1:
        st.dataframe(pd.DataFrame([{'File':path.name,'Size':size_text(path.stat().st_size)} for path in found[:500]]),hide_index=True,width='stretch',height=200)
    sheet=_sheet_picker(found[0],found[0].name,key+'-sheet') if suffix=='.xlsx' else 0
    delimiter,names=None,None
    if suffix in ('.csv','.tsv'):
        delimiter=st.selectbox('Separator',[None,',','\t',';','|'],key=key+'-separator',format_func=lambda v:'By extension: comma for CSV, tab for TSV' if v is None else repr(v))
        names=_header_options(key)
        with found[0].open('rb') as stream:
            _delimited_preview(stream.read(65536),found[0].name,delimiter or ('\t' if suffix=='.tsv' else ','),names)
    stem=found[0].stem if len(found)==1 else found[0].parent.name
    name=st.text_input('New table name',_available_name(workspace,stem),key=key+'-name')
    detect=st.checkbox(DETECT_LABEL,key=key+'-detect',help=DETECT_HELP) if suffix in ('.csv','.tsv') and len(found)==1 else False
    synthetic=st.checkbox('This is synthetic test data',key=key+'-synthetic')
    if not st.button('Import from this Mac',key=key+'-import',type='primary'):return
    if names==[]:
        st.warning('Enter the column names, or turn off the no-header option.');return
    status=st.empty()
    provenance={'origin':'synthetic' if synthetic else 'local_files'}
    try:
        with st.spinner('Importing and checking all rows. Large files can take several minutes…'):
            if len(found)==1 and detect:
                info,detected=_import_detected(workspace,found[0],name,delimiter,names,provenance)
            elif len(found)==1:
                info=workspace.add_file(found[0],name,sheet=sheet,delimiter=delimiter,column_names=names,provenance=provenance,progress=status.caption)
            else:
                info=workspace.add_files(found,name,delimiter=delimiter,column_names=names,provenance=provenance,progress=status.caption)
    except Exception as exc:
        st.error(f'{exc}. No partial table was created.');return
    messages=[('success',f'{name}: {info["rows"]:,} rows imported. {len(info["columns"])} fields detected. Review meaning and quality before defining metrics.')]
    if len(found)==1 and detect: messages.append(('info',_detection_message(detected)))
    messages+=[('warning',warning) for warning in info.get('import_warnings',[])]
    st.session_state[message_key]=messages
    st.session_state['ux-last-import-'+str(workspace.directory)]=name
    st.session_state['ux-data-mode-pending-'+str(workspace.directory)]='Dataset library'
    st.rerun()


def _import_datasets(workspace,message_key):
    if IN_BROWSER:
        st.caption('Your files stay in this browser tab. Files up to about 100 MB work well; for larger files, folders and databases, use InsightPilot on your computer.')
        tabs=[st.container()]
    else:tabs=st.tabs(['Files','File or folder on this Mac','Local databases','HTTP API','PostgreSQL','Event logs'])
    with tabs[0]:
        files=st.file_uploader('Dataset files',type=['csv','tsv','xlsx','parquet','json','jsonl','ndjson'],accept_multiple_files=True,key=message_key+'-files')
        delimiter=st.selectbox('Delimited text separator',[None,',','\t',';','|'],format_func=lambda v:'By extension: comma for CSV, tab for TSV' if v is None else repr(v))
        names=_header_options(message_key+'-upload') if any(Path(upload.name).suffix.lower() in ('.csv','.tsv') for upload in files or []) else None
        if files:
            with st.expander('Preview source parsing',expanded=True):
                for upload in files:
                    if Path(upload.name).suffix.lower() not in ('.csv','.tsv'): continue
                    _delimited_preview(upload.getbuffer(),upload.name,delimiter or ('\t' if upload.name.lower().endswith('.tsv') else ','),names)
        sheets={upload.name:_sheet_picker(upload,upload.name,message_key+'-sheet-'+upload.name) for upload in files or [] if upload.name.lower().endswith('.xlsx')}
        with st.form('universal-upload'):
            detect=st.checkbox(DETECT_LABEL,help=DETECT_HELP)
            synthetic=st.checkbox('These files are synthetic test data')
            submitted=st.form_submit_button('Import tables')
        if submitted:
            messages=[]
            if not files: messages.append(('warning','Choose at least one file.'))
            if names==[]:
                messages.append(('warning','Enter the column names, or turn off the no-header option.'));files=[]
            for file in files or []:
                folder=workspace.directory/'incoming'; folder.mkdir(exist_ok=True)
                path=folder/(uuid.uuid4().hex+Path(file.name).suffix.lower())
                path.write_bytes(file.getvalue())
                name=_available_name(workspace,Path(file.name).stem)
                columns=names if Path(file.name).suffix.lower() in ('.csv','.tsv') else None
                try:
                    with st.spinner(f'Importing {file.name}; checking all rows…'):
                        provenance={'filename':file.name,'origin':'synthetic' if synthetic else 'user_upload'}
                        detected=None
                        if detect and Path(file.name).suffix.lower() in ('.csv','.tsv'):
                            info,detected=_import_detected(workspace,path,name,delimiter,columns,provenance,label=file.name)
                        else:
                            info=workspace.add_file(path,name,sheet=sheets.get(file.name,0),delimiter=delimiter,column_names=columns,provenance=provenance)
                    messages.append(('success',f'{name}: {info["rows"]:,} rows imported. {len(info["columns"])} fields detected. Review meaning and quality before defining metrics.'))
                    if detected: messages.append(('info',_detection_message(detected)))
                    st.session_state['ux-last-import-'+str(workspace.directory)]=name
                    st.session_state['ux-data-mode-pending-'+str(workspace.directory)]='Dataset library'
                    for warning in info.get('import_warnings',[]):messages.append(('warning',warning+' Source bytes were retained; re-import with the intended separator into a new table if needed.'))
                except Exception as exc: messages.append(('error',f'{file.name}: {exc}. Other successful imports are retained; this file did not create a partial table.'))
                finally: path.unlink(missing_ok=True)
            st.session_state[message_key]=messages
            st.rerun()
        st.caption('CSV/TSV, flat Parquet, JSON and Excel stream into DuckDB. Up to 100 million rows and 1,000 columns; browser uploads are limited to 1 GB per file; use File or folder on this Mac for anything larger. '
                   'JSON must be a flat array; JSON Lines uses one object per line. '
                   'Malformed input is rejected atomically, with its original file and a rejection receipt retained.')
    if IN_BROWSER:return
    with tabs[1]:_import_from_path(workspace,message_key)
    with tabs[2]:
        path=st.text_input('Local SQLite or DuckDB source path',key='universal-db-path')
        if path and Path(path).is_file():
            try:
                source_table=st.selectbox('Source database table',database_tables(path))
                target=st.text_input('Imported table name','database_table')
                if st.button('Import read-only database snapshot'):
                    import_database(workspace,path,source_table,target); st.rerun()
            except Exception as exc: st.error(str(exc))
        st.caption('Source data is opened read-only. The extracted table is copied into this workspace; source database files are not edited.')
    with tabs[3]:
        with st.form('universal-api'):
            url=st.text_input('HTTPS API base URL')
            name=st.text_input('Table name','api_records')
            records_key=st.text_input('Top-level record array key (blank = root array)')
            page=st.text_input('Page-number parameter','page'); size=st.text_input('Page-size parameter','per_page')
            per_page=st.number_input('Records per page',min_value=1,max_value=1000,value=100)
            token=st.text_input('Bearer-token environment variable name (optional)')
            confirmed=st.checkbox('I have verified this API’s pagination contract and am authorized to read it.')
            submitted=st.form_submit_button('Fetch configured API')
        if submitted:
            if not confirmed: st.warning('Confirm the source and pagination contract before requesting it.')
            else:
                import_api(workspace,url,name,records_key=records_key or None,page_parameter=page,
                           size_parameter=size,page_size=int(per_page),token_variable=token or None)
                st.rerun()
        st.caption('At most 50 pages / 100,000 records, with rate spacing and an empty terminal page required. '
                   'No redirects or arbitrary next-page links. Credentials are read from secure process configuration and never saved in receipts. Network policy still applies.')
    with tabs[4]:
        with st.form('universal-postgres'):
            variable=st.text_input('DSN environment variable name','INSIGHTPILOT_POSTGRES_DSN')
            schema=st.text_input('Source schema','public'); table=st.text_input('Source table')
            target=st.text_input('Target table name','postgres_records')
            submitted=st.form_submit_button('Import PostgreSQL snapshot')
        if submitted:
            try: import_postgres(workspace,schema,table,target,dsn_variable=variable)
            except ValueError: raise
            except Exception as exc:
                raise ValueError(f'PostgreSQL import could not finish ({type(exc).__name__}). Verify the configured read-only connection, schema/table, network access and source permissions.') from exc
            st.rerun()
        st.caption('Optional postgres extra and a configured reachable database are required. Server cursor, read-only transaction and statement timeout are enforced. No credentials are entered here.')
    with tabs[5]:
        st.caption('Import XES/XES.GZ using the existing streaming parser. The original log and parser database are retained. Cases and events enter the same catalog as all other datasets; review their definitions before analysis.')
        xes=st.file_uploader('XES event log',type=['xes','gz'])
        prefix=st.text_input('Event table prefix','eventlog')
        if st.button('Import event log'):
            if xes is None: st.warning('Choose an event log first.')
            else:
                from .process import import_xes
                incoming=workspace.directory/'incoming'; incoming.mkdir(exist_ok=True)
                suffix='.xes.gz' if xes.name.lower().endswith('.gz') else '.xes'
                path=incoming/(uuid.uuid4().hex+suffix); path.write_bytes(xes.getvalue())
                import_xes(workspace,path,prefix)
                path.unlink(); st.success('Imported cases and events into the shared catalog.'); st.rerun()


def relationship_editor(workspace):
    st.subheader('Model relationships')
    st.caption('Keys are suggestions to investigate, not proof of entity identity. Exact text equality preserves leading zeros; NULL keys do not match.')
    st.caption('Automatic screening checks at most 50 same-name key candidates; additional relationships can be validated manually below.')
    tables=workspace.tables();largest=max(info['rows'] for info in tables.values())
    confirmed='rel-check-large-'+str(workspace.directory)
    if largest>RELATIONSHIP_CHECK_MAX_ROWS and not st.session_state.get(confirmed):
        st.info(f'Relationship checks read every row, and the largest table here has {largest:,} rows, so they run only when you ask.')
        if st.button('Check relationships',key=confirmed+'-button'):
            st.session_state[confirmed]=True;st.rerun()
        return
    with st.spinner('Checking relationships across every row…'):suggestions=suggest_relationships(workspace)
    if suggestions:
        st.dataframe(pd.DataFrame([{'left':r['left'],'left key':r['left_key'],'right':r['right'],'right key':r['right_key'],
            'cardinality':r['cardinality'],'unmatched left':r['left_unmatched_rows'],'basis':r['basis']} for r in suggestions]),hide_index=True,width='stretch')
    default=suggestions[0] if suggestions else None
    names=list(workspace.tables()); left,right=st.columns(2)
    l=left.selectbox('Left fact table',names,index=names.index(default['left']) if default else 0,key='rel-left')
    r=right.selectbox('Right related table',names,index=names.index(default['right']) if default else 1,key='rel-right')
    lc,rc=workspace.columns(l),workspace.columns(r)
    lk=left.selectbox('Left key',lc,index=lc.index(default['left_key']) if default and default['left']==l else 0,key='rel-lkey-'+l)
    rk=right.selectbox('Right key',rc,index=rc.index(default['right_key']) if default and default['right']==r else 0,key='rel-rkey-'+r)
    if l==r: st.info('Select two different tables.'); return
    relation=inspect_relationship(workspace,l,lk,r,rk)
    st.write(f'**{relation["cardinality"]}** · {relation["left_rows"]:,} left rows → {relation["left_join_rows"]:,} rows after a left join')
    st.write(f'Unmatched: {relation["left_unmatched_rows"]:,} left / {relation["right_unmatched_rows"]:,} right. '
             f'Duplicate key occurrences: {relation["left_duplicate_keys"]:,} left / {relation["right_duplicate_keys"]:,} right.')
    how=st.selectbox('Join preview type',['left','inner','full'])
    if relation['inner_join_rows']>JOIN_PREVIEW_MAX_ROWS:
        st.warning(f'No preview: these keys would produce {relation["inner_join_rows"]:,} joined rows, which usually means they do not identify the same thing. Choose a more specific key.')
    else:st.dataframe(join_preview(workspace,relation,how),hide_index=True,width='stretch')
    acknowledged=st.checkbox('I understand and accept left-side row multiplication',disabled=relation['left_join_rows']<=relation['left_rows'])
    if st.button('Save validated relationship'):
        save_relationship(workspace,l+'_'+lk+'__'+r+'_'+rk,relation,allow_multiplication=acknowledged)
        st.success('Relationship saved with its versions and cardinality receipt. Analytical metrics still require a unique right-side key.')
    with st.expander('Relationship evidence'): st.json(relation)


OPERATIONS={'numeric':'Turn text into numbers','date':'Turn text into dates','date_parts':'Build a date from year, month and day','trim':'Remove spaces around values',
    'nullify':'Treat a value as empty','deduplicate':'Remove exact duplicate rows','rename':'Rename a column','select':'Keep only some columns','fill_missing':'Fill empty values'}


AUTOMATIC_FIX_ROWS=1_000_000


def suggested_fixes(workspace,table,automatic=False):
    """Find safe fixes on request, show each one, and apply the chosen ones as one version."""
    from . import cleaning
    info=workspace.info(table);version=info['current'];key='fixes-'+version
    if automatic:
        # Right after an import: show the card only when there is something to fix.
        if key not in st.session_state and info['rows']<=AUTOMATIC_FIX_ROWS:
            with st.spinner('Checking formats…'):st.session_state[key]=cleaning.suggest(workspace,table)
        if not st.session_state.get(key,([],[]))[0]:return
        st.subheader('Some values need a small fix first')
    else:st.markdown('**Suggested fixes**')
    if not automatic and st.button('Look for fixes',key='find-fixes-'+table,type='primary' if key not in st.session_state else 'secondary'):
        with st.spinner('Checking every column…'):st.session_state[key]=cleaning.suggest(workspace,table)
    if key not in st.session_state:st.caption('Finds extra spaces, words that mean “empty”, numbers with currency or comma formats, mixed yes/no spellings and dates in other formats.');return
    fixes,decisions=st.session_state[key]
    if fixes:
        frame=pd.DataFrame([{'Fix':True,'Column':f['column'],'Change':f['change'],'Rows':f['rows'],'Why':f['why']} for f in fixes])
        chosen=st.data_editor(frame,hide_index=True,width='stretch',disabled=['Column','Change','Rows','Why'],key='fix-table-'+version)
        steps=[f['step'] for f,use in zip(fixes,chosen.Fix) if use]
        if st.button(f'Apply {len(steps)} fix'+('' if len(steps)==1 else 'es'),type='primary',disabled=not steps,key='apply-fixes-'+table):
            cleaning.apply(workspace,table,steps);st.session_state['clean-message']=f'{len(steps)} fixes applied as a new version. Undo them under History & undo.';st.rerun()
    else:st.success('Nothing needs fixing: no extra spaces, odd number or date formats, or words that mean “empty”.')
    if decisions:
        st.markdown('**You decide**');st.dataframe(pd.DataFrame(decisions,columns=['Column','What was found','Rows','What to do']),hide_index=True,width='stretch')


def quality_editor(workspace,table,report,measures=None):
    info=workspace.info(table)
    from . import cleaning
    from .ui_setup import setup_card
    from .ui_workflow import quality_overview
    message=st.session_state.pop('clean-message',None)
    if message:st.success(message)
    problems,fix,meaning,measure_tab,history=st.tabs(['Problems found','Fix & clean','Columns','Measures','History & undo'])
    with problems:quality_overview(report,info)
    with fix:
        for warning in info.get('import_warnings',[]):st.warning(warning)
        suggested_fixes(workspace,table)
        st.divider();st.markdown('**Change one thing yourself**')
        operation=st.selectbox('Preparation operation',list(OPERATIONS),format_func=OPERATIONS.get)
        col=st.selectbox('Preparation column',info['columns'],key='prepare-column-'+table)
        spec={'kind':operation,'column':col}
        if operation=='numeric':
            spec['decimal']=st.selectbox('Decimal separator',['.',','])
            spec['thousands']=st.selectbox('Thousands separator',[None,',','.',' '],format_func=lambda v:'None' if v is None else repr(v))
        elif operation=='date': spec['format']=st.selectbox('Explicit date format',[None,'%d/%m/%Y','%m/%d/%Y','%Y-%m-%d','%Y'],format_func=lambda v:'ISO / UTC dates' if v is None else v)
        elif operation=='date_parts':
            for part in ('year','month','day'): spec[part]=st.selectbox('Date '+part+' column',info['columns'],key='date-part-'+part)
            spec['new_name']=st.text_input('New date column name','record_date')
        elif operation=='rename': spec['new_name']=st.text_input('New column name')
        elif operation=='select': spec['columns']=st.multiselect('Columns to retain',info['columns'],default=info['columns'])
        elif operation=='nullify': spec['value']=st.text_input('Exact literal to treat as missing')
        elif operation=='fill_missing':
            spec['strategy']=st.selectbox('Fill strategy',['constant','median','mean','mode'],key='fill-strategy-'+table)
            if spec['strategy']=='constant': spec['value']=st.text_input('Fill value',key='fill-value-'+table)
            other=st.selectbox('Only where another column equals (optional)',[None]+[c for c in info['columns'] if c!=col],key='fill-condition-'+table,
                               format_func=lambda v:'Every missing value' if v is None else v)
            if other: spec['condition']={'column':other,'value':st.text_input('Value of '+other,key='fill-condition-value-'+table)}
            spec['indicator']=st.checkbox(f'Add {col}_was_missing (1 where the value was missing)',key='fill-indicator-'+table)
            st.caption('Median and mean need a numeric column; mode ties go to the smallest value. Filled row IDs are kept in a ledger.')
        st.caption('This makes a new version; you can go back under History & undo. Values that cannot be converted become empty and are listed there.')
        if st.button('Apply preparation to a new version',type='primary'):
            cleaning.transform(workspace,table,spec); st.rerun()
    with meaning:
        setup_card(workspace,table,report)
        query=st.text_input('Find a column',key='column-search-'+table)
        catalog=[{'Column':c['column'],'Looks like':c['inferred_type'],'Missing':c['missing'],
            'Different values':c['distinct'],'Empty-like words':c['potential_missing_markers'],'Numbers':c['numeric_values'],'Dates':c['recognized_dates']}
            for c in report['columns']
            if query.lower() in c['column'].lower()]
        st.dataframe(pd.DataFrame(catalog),hide_index=True,width='stretch')
        col=st.selectbox('Look at one column',info['columns'])
        detail=next(c for c in report['columns'] if c['column']==col)
        for hypothesis in detail['candidates']:
            st.write('**Possible '+hypothesis['role']+'** · '+hypothesis['confidence']+'. '+hypothesis['basis'])
        if detail['key_candidate']: st.caption('Values are unique and nonmissing in this version; business key identity still needs confirmation.')
        if detail['statistics']:
            st.dataframe(pd.DataFrame(detail['statistics'].items(),columns=['Statistic','Value']),hide_index=True,width='stretch')
        with st.expander('Set units, date meaning and row meaning for this column'):
            sem=info.get('semantics',{})
            with st.form('field-review-'+table+'-'+col):
                role=st.selectbox('Field role',ROLES,index=ROLES.index(info['roles'].get(col,'unassigned')))
                unit=st.text_input('Field units / currency',sem.get('units',{}).get(col,''))
                purpose=st.text_input('Timestamp purpose',sem.get('date_purposes',{}).get(col,''))
                grain=st.text_input('Reviewed row grain',info['grain'])
                basis=st.checkbox('Use this field as the shared date basis',value=sem.get('date_basis')==col)
                reviewed=st.checkbox('I confirm these field definitions and row grain')
                apply=st.form_submit_button('Approve field definition')
            if apply:
                if not reviewed: st.warning('Confirm the definitions before approval.')
                else:
                    roles=info['roles']|{col:role}; units=sem.get('units',{})|{col:unit}; purposes=sem.get('date_purposes',{})|{col:purpose}
                    selected=col if basis else None if sem.get('date_basis')==col else sem.get('date_basis')
                    workspace.approve_semantics(table,roles,grain,units=units,date_purposes=purposes,date_basis=selected)
                    st.session_state['ux-date-basis-'+str(workspace.directory)+'-'+table]=selected
                    st.rerun()
        with st.expander('What this dataset may support'):
            st.write(report['understanding']['type_hypothesis'])
            st.write(report['understanding']['row_grain_hypothesis'])
            st.write('Row grain: '+info['grain'])
            st.write('**Possible analyses**'); st.markdown('\n'.join('- '+v for v in report['possible_analyses']))
            st.write('**Definitions and limitations**'); st.markdown('\n'.join('- '+v for v in report['unsupported_without_definitions']))
            date_fields={c['column']:c['date_range'] for c in report['columns'] if 'date_range' in c}
            if date_fields:
                st.write('**Observed date coverage**')
                for field,(start,end) in date_fields.items(): st.write(f'{field}: {start} to {end}. Source completeness is not inferred.')
        with st.expander('Detailed roles for all columns'):
            suggestions=safe_role_suggestions(report,info)
            st.caption('The editor prefills generic measure/category suggestions from automatic profiling. Review several together, confirm the row grain and save once. Suggestions do not approve units, financial meanings, outcomes or dates; nothing is saved until you confirm.')
            with st.form('universal-roles-'+str(workspace.directory)+'-'+table):
                grain=st.text_input('What does one row represent?',info['grain'])
                semantics=info.get('semantics',{})
                frame=pd.DataFrame({'column':info['columns'],'role':[suggestions.get(c,info['roles'].get(c,'unassigned')) for c in info['columns']],
                    'units':[semantics.get('units',{}).get(c,'') for c in info['columns']],
                    'date purpose':[semantics.get('date_purposes',{}).get(c,'') for c in info['columns']]})
                changed=st.data_editor(frame,hide_index=True,disabled=['column'],width='stretch',
                    column_config={'role':st.column_config.SelectboxColumn('Role to review',options=ROLES,required=True)})
                date_options=[None]+[c['column'] for c in report['columns'] if c['recognized_dates']]
                basis=st.selectbox('Default analytical date basis',date_options,
                    index=date_options.index(semantics.get('date_basis')) if semantics.get('date_basis') in date_options else 0,
                    format_func=lambda x:'No date basis selected' if x is None else x)
                st.caption('Describe each timestamp separately: observation, transaction, completion, ingestion, scheduled or another event. A trend never silently chooses the first timestamp.')
                approved=st.checkbox('I have reviewed the row grain, field definitions and units.')
                submitted=st.form_submit_button('Save reviewed definitions')
            if submitted:
                if not approved: st.warning('Review the definitions before approval.')
                elif not grain.strip() or grain.startswith('Unconfirmed'):st.warning('Describe what one row represents before approving business definitions. Basic descriptive statistics are already available without this approval.')
                else:
                    workspace.approve_semantics(table,dict(zip(changed.column,changed.role)),grain,
                        units=dict(zip(changed.column,changed.units)),date_purposes=dict(zip(changed.column,changed['date purpose'])),date_basis=basis)
                    st.session_state['ux-date-basis-'+str(workspace.directory)+'-'+table]=basis
                    st.rerun()
    with measure_tab:
        metric_editor(workspace,table)
        if measures:measures()
    with history:
        versions=info['versions']
        version=st.selectbox('Version',list(range(len(versions))),index=next(i for i,v in enumerate(versions) if v['table']==info['current']),
            format_func=lambda i:f'{i+1} · {versions[i]["operation"]["kind"]} · {versions[i]["rows"]:,} rows · {versions[i]["errors"]:,} conversion errors')
        if st.button('Go back to this version'):
            workspace.activate(table,versions[version]['table']); st.rerun()
        filled=workspace.filled_rows(table)
        if len(filled):
            receipt=next(v for v in versions if v['table']==info['current'])['operation']
            st.info(f'This version filled {receipt["filled"]:,} missing values in {receipt["column"]} with {receipt["fill_value"]!r} ({receipt["strategy"]}). Filled rows (first 1,000):')
            st.dataframe(filled,hide_index=True,width='stretch')
        errors=workspace.conversion_errors(table)
        if len(errors):
            st.warning('Conversion errors were retained, not silently discarded. Showing at most 1,000; the complete ledger remains in the workspace database.')
            st.dataframe(errors,hide_index=True,width='stretch')
        with st.expander('Every step in detail'): st.json(info,expanded=False)


def metric_editor(workspace,table):
    with st.expander('Define a reusable metric'):
        st.caption('Use sum("amount"), avg("duration"), median("value"), count(), count("field"), distinct("customer") '
                   ', valid("numeric field"), count_if("delay", ">", 15) and + − × /. '
                   'valid counts finite numeric inputs. Ratios aggregate their numerator and denominator separately. A zero denominator returns unavailable.')
        templates={'Custom expression':None,'Row count':'count()', 'Distinct entities':'distinct',
                   'Average value':'avg','Total value':'sum','Quantity × unit price':'product','Average per entity':'ratio'}
        template=st.selectbox('Metric starting point',list(templates))
        selected=[]
        fields=workspace.columns(table)
        if templates[template] in ('distinct','avg','sum','product','ratio'):
            selected.append(st.selectbox('Metric input field',fields,key='metric-template-first-'+table))
        if templates[template] in ('product','ratio'):
            selected.append(st.selectbox('Second metric input',fields,key='metric-template-second-'+table))
        # JSON string literals are also valid literal strings in the safe expression language.
        quoted=[json.dumps(v) for v in selected]
        operation=templates[template]
        formula_default=(f'{operation}({quoted[0]})' if operation in ('distinct','avg','sum') else
            f'sum({quoted[0]} * {quoted[1]})' if operation=='product' else
            f'sum({quoted[0]}) / distinct({quoted[1]})' if operation=='ratio' else 'count()')
        st.caption('Templates are a starting point. Review row grain, units, eligibility, and missing inputs. The same validated calculation language checks every saved definition.')
        with st.form('universal-metric-'+str(workspace.directory)+'-'+table):
            name=st.text_input('Metric name'); formula=st.text_input('Aggregate formula',formula_default,key='metric-formula-'+table+'-'+template+'-'+repr(selected))
            description=st.text_input('Metric definition / interpretation')
            unit=st.text_input('Units or currency','records')
            limitations=st.text_input('Known metric limitations','Review source coverage, missing inputs, row grain and double counting.')
            denominator=st.text_input('Eligible denominator / missing-value policy','')
            currency=st.text_input('Currency code (optional)','')
            submitted=st.form_submit_button('Validate and save metric')
        if submitted:
            save_metric(workspace,table,Metric(name,formula,description,unit,limitations,denominator,currency))
            st.session_state['select-new-metric-'+str(workspace.directory)+'-'+table]=name
            st.rerun()
        st.code('quantile("value", 0.9)\nsum_if("amount", "status", "==", "eligible")\nsum("quantity" * "price")\ncount_if("outcome", "==", "Yes") / count("outcome")\nweighted_avg("rate", "eligible")',language='python')
        st.caption('Derived row arithmetic is compiled safely. Quantiles and weighted averages are recomputed from eligible rows; rates are never summed. Use an explicit eligible denominator and reviewed currency/units.')
