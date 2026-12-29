"""Workflow presentation over the existing workspace, profile and Engine services."""
from datetime import datetime, timezone
from html import escape

import pandas as pd
import streamlit as st

from .engine import Engine, frame_of
from .profile import numeric_status
from .store import Workspace
from .workspace_labels import catalog, metadata

# Page identifiers are stored inside saved views and projects, so they never change; people see MENU labels.
MENU = {
    'Workspace Home': (':material/home:', 'Home'),
    'Data Hub': (':material/upload_file:', 'Add data'),
    'Quality & Preparation': (':material/fact_check:', 'Check & clean'),
    'Overview': (':material/dashboard:', 'Dashboard'),
    'Explore': (':material/bar_chart:', 'Charts & pivot'),
    'SQL Lab': (':material/terminal:', 'SQL'),
    'BI Studio': (':material/space_dashboard:', 'BI Studio'),
    'Automatic Analysis': (':material/auto_awesome:', 'Automatic report'),
    'Advanced': (':material/functions:', 'Statistics'),
    'AI Analyst': (':material/chat:', 'AI analyst'),
    'Investigate': (':material/search:', 'Investigate'),
    'Reports': (':material/description:', 'Reports'),
}
PAGES = list(MENU)


def scope_filters(filters):
    labels={'eq':'=','ne':'≠','gt':'>','gte':'≥','lt':'<','lte':'≤','from':'from','through':'through','in':'is one of','is_missing':'is missing','not_missing':'is not missing'}
    descriptions=[]
    for item in filters:
        column=item['column'];operator=item['operator'];value=item.get('value')
        label=labels.get(operator.removesuffix('_numeric'),operator)
        descriptions.append(column+' '+label+('' if operator in ('is_missing','not_missing') else ' '+('Missing' if value is None else ', '.join('Missing' if v is None else str(v) for v in value) if isinstance(value,(list,tuple)) else str(value))))
    return '; '.join(descriptions) or 'No row filters'


def saved_when(value):
    """Readable local time for a stored UTC save timestamp; unknown stays unknown."""
    if not value:return 'unknown · preserved legacy project'
    try:moment=datetime.fromisoformat(str(value))
    except ValueError:return str(value)
    if moment.tzinfo is None:moment=moment.replace(tzinfo=timezone.utc)
    local=moment.astimezone()
    return local.strftime('%d %b %Y · %H:%M ')+(local.tzname() or '')


def card_description(info,record):
    if info.get('purpose') or info.get('description'):return info.get('purpose') or info['description']
    return 'Preserved existing project' if record.get('legacy') else 'No purpose or description added'


def go(page, *, table=None, presets=None):
    if page not in PAGES:raise ValueError('Choose an available workspace page.')
    st.session_state['pending-view-layout']={'page':page,'presets':presets or {}}
    if table:
        st.session_state['ux-pending-table']=table
        st.session_state.pop('ux-last-import-'+st.session_state.get('universal-directory',''),None)
    st.rerun()


PAGE_COPY = {
    'Workspace Home': ('Data Analysis', 'Drop in a file, see what it says, and share the result.'),
    'Data Hub': ('Add data', 'Bring in files, databases or web data. Your originals are never changed.'),
    'Quality & Preparation': ('Check & clean', 'See what is missing or odd, fix it with undo, and say what each column means.'),
    'Overview': ('Dashboard', 'Your main number, its trend and the groups behind it. Use the filters to look closer.'),
    'Explore': ('Charts & pivot', 'Compare groups, see how numbers spread, and build pivot tables.'),
    'SQL Lab': ('SQL', 'Ask any question in SQL. Start from an example and change it.'),
    'BI Studio': ('BI Studio', 'Build report pages with DAX measures, slicers and visuals, like in Power BI.'),
    'Automatic Analysis': ('Automatic report', 'Pick the column you care about and get one complete report.'),
    'Advanced': ('Statistics', 'Tests, regression, forecasts, cohorts, funnels and clusters.'),
    'AI Analyst': ('AI analyst', 'Ask questions in plain words, answered by a model that runs on your computer.'),
    'Investigate': ('Investigate', 'Find out which groups explain a change, and write down what you learned.'),
    'Reports': ('Reports', 'Put saved charts, tables and findings into one report you can share.'),
}


def menu_label(page):
    icon,name=MENU[page]
    return icon+'\u2002'+name


def navigation(workspace,menu=None):
    """The left menu and a one-line page header. Returns the chosen page identifier."""
    st.session_state.setdefault('universal-page','Workspace Home')
    if st.session_state['universal-page'] not in PAGES:st.session_state['universal-page']='Workspace Home'
    with (menu or st.sidebar).container(key='main-menu'):
        page=st.radio('Menu',PAGES,key='universal-page',format_func=menu_label,label_visibility='collapsed')
    # Streamlit keeps the old scroll position, which would open the new page halfway down. The script runs again only
    # when its text changes, and it is always present: an element that comes and goes makes the browser rebuild the page below it.
    with st.container(key='page-top'):
        st.html(f'<script>/* {page} */document.querySelector(\'[data-testid="stMain"]\')?.scrollTo(0,0)</script>',unsafe_allow_javascript=True)
    title,copy=PAGE_COPY[page];item=metadata(workspace)
    project='<span class="ip-tag">'+escape(item['name'])+'</span>' if item['status']=='named' else ''
    st.markdown('<div class="ip-head"><h1>'+escape(title)+'</h1>'+project+'<p>'+escape(copy)+'</p></div>',unsafe_allow_html=True)
    return page


def project_summary(workspace):
    tables=workspace.tables();layouts=workspace.saved_objects('layout')
    reports=sum(k.startswith('ux.report:') for k in layouts)
    briefs=sum(k.startswith('ux.investigation:') for k in layouts)
    blocks=len(workspace.saved_objects('block'));views=len(workspace.saved_objects('view'))
    stage='Report draft saved' if reports else 'Investigation saved' if briefs else 'Evidence saved' if blocks else 'Analysis saved' if views else 'Data imported' if tables else 'Ready for data'
    activity=datetime.fromtimestamp((workspace.directory/'workspace.duckdb').stat().st_mtime,timezone.utc).strftime('%d %b %Y, %H:%M UTC')
    return {'tables':tables,'reports':reports,'investigations':briefs,'blocks':blocks,'views':views,'stage':stage,'activity':activity}


START_TILES = [
    ('Overview','Dashboard','See the main numbers, trends and groups at a glance.'),
    ('Explore','Charts & pivot','Compare, rank and cross any two fields.'),
    ('SQL Lab','SQL','Query your data, starting from ready examples.'),
    ('BI Studio','BI Studio','Report pages with DAX, slicers and visuals.'),
    ('Automatic Analysis','Automatic report','One complete report about one column.'),
    ('Quality & Preparation','Check & clean','Find problems and fix them with undo.'),
]


def tool_tiles(clickable=True):
    for start in range(0,len(START_TILES),3):
        for column,(page,title,text) in zip(st.columns(3),START_TILES[start:start+3]):
            with column.container(border=True,height='stretch',key='tile-'+page.split()[0].lower()):
                st.markdown(f'#### {MENU[page][0]} {title}');st.caption(text)
                if clickable and st.button('Open '+title,key='home-open-'+page):go(page)


def home(workspace,table=None,report=None):
    from .ui_setup import load_sample,quick_upload,setup_card
    from .ui_workspaces import request_transition,root_directory
    from .projects import saved_info
    tables=workspace.tables()
    if not tables:
        with st.container(border=True,key='start-card'):
            left,right=st.columns([1.6,1],gap='large')
            with left:
                st.subheader('Add your data')
                quick_upload(workspace,'home-upload')
            with right:
                st.subheader('No file at hand?')
                st.write('Open an invented table of shop orders and try every page with it.')
                if st.button('Try with sample data',type='primary',width='stretch',key='home-sample'):load_sample(workspace)
                if st.button('More ways to add data',width='stretch',key='home-more-sources'):go('Data Hub')
        steps=[('Add a file','Excel, CSV, Parquet or JSON. The original is never changed.'),
               ('Check the columns','InsightPilot suggests what is a date, a number or a group. You confirm once.'),
               ('Get answers','Open any tool below, then download a report to share.')]
        st.markdown('<div class="ip-steps">'+''.join(f'<div><b>{title}</b>{text}</div>' for title,text in steps)+'</div>',unsafe_allow_html=True)
        st.subheader('What you can do here')
        tool_tiles(False)
    else:
        info=workspace.info(table) if table else next(iter(tables.values()))
        st.markdown(f'**{info["source"].get("filename",table)}** · {info["rows"]:,} rows · {len(info["columns"])} columns'+(f' · {len(tables)} datasets in this project' if len(tables)>1 else ''))
        if table and report and not info.get('semantics',{}).get('reviewed'):setup_card(workspace,table,report)
        st.subheader('What do you want to do?')
        tool_tiles()
        with st.expander('Add another file'):quick_upload(workspace,'home-upload-more')
        objects=[]
        for kind,category in [('view','View'),('block','Chart or table'),('query','SQL query'),('layout','Document')]:
            for name,value in workspace.saved_objects(kind).items():
                if kind=='layout' and not name.startswith(('ux.report:','ux.investigation:')):continue
                evidence=value.get('evidence')
                objects.append({'Name':name.removeprefix('ux.report:').removeprefix('ux.investigation:'),'Type':category,
                    'Saved':saved_when(value.get('updated_at') or evidence.get('executed_at')) if value.get('updated_at') or isinstance(evidence,dict) and evidence.get('executed_at') else 'In this project'})
        if objects:
            st.subheader('Recent work');st.dataframe(pd.DataFrame(objects[-8:][::-1]),hide_index=True,width='stretch')
        if any(t['source']['origin']=='synthetic' for t in tables.values()):st.caption('SYNTHETIC DATA · This project contains invented practice data.')
    peers=catalog(root_directory())
    if peers:
        st.subheader('Saved projects')
        query=st.text_input('Find a project',placeholder='Search by name or purpose') if len(peers)>1 else ''
        visible=[p for p in peers if query.casefold() in (metadata(p)['name']+' '+metadata(p)['description']+' '+metadata(p).get('purpose','')).casefold()]
        if not visible:st.info('No saved project matches.')
        if len(visible)>12:st.caption('Showing the first 12 matches. Search to find another saved project.')
        columns=st.columns(2)
        for index,peer in enumerate(visible[:12]):
            info=metadata(peer);summary=project_summary(peer);tag=info['id'];record=saved_info(peer)
            with columns[index%2].container(border=True,key='ux-project-'+tag):
                st.text(info['name'] if info['status']=='named' else 'Legacy unnamed project')
                st.caption(card_description(info,record))
                st.text('Dataset: '+(', '.join(t.get('display_name') or t['source'].get('filename',name) for name,t in summary['tables'].items()) or 'No dataset'))
                st.caption('Last saved: '+saved_when(record['last_saved']))
                left,right=st.columns(2)
                if left.button('Open',key='ux-open-'+tag,width='stretch'):request_transition('open',peer.directory)
                if right.button('Delete',key='project-delete-'+tag,width='stretch'):
                    st.session_state['_project-delete-target']=str(peer.directory);st.rerun()
    st.caption('Nothing is saved until you press **Save Project** in the left panel.')


def active_scope(engine,metric):
    """One line that says exactly which rows and which number the page shows."""
    with st.container(key='active-scope'):
        left,right=st.columns([6,1],vertical_alignment='center')
        rows=engine.count();total=engine.info['rows']
        parts=['**'+str(engine.info['source'].get('filename',engine.table)).replace('*','')+'**',f'{rows:,} rows' if rows==total else f'{rows:,} of {total:,} rows',
               'Number of rows' if metric.name=='Records' else metric.name]
        if engine.context.date_basis:parts.append(engine.context.date_basis+' by '+engine.context.time_grain)
        if engine.filters:parts.append('Filters: '+scope_filters([{'column':f.column,'operator':f.operator,'value':f.value} for f in engine.filters]))
        left.markdown(' · '.join(parts))
        if right.button('Filters',width='stretch',key='open-filters',help='Opens the filters in the left panel.'):
            st.session_state['ux-show-filters']=True;st.rerun()


def quality_findings(report,info):
    review=[];optional=[];usable=[];rows=report['rows']
    for item in report['columns']:
        name=item['column'];present=rows-item['missing']
        if item['missing']:review.append({'Field':name,'Review':'Missing values','Details':f'{item["missing"]:,} NULL/blank ({item["missing"]/rows:.1%} of rows). Meaning is not inferred.'})
        if item['potential_missing_markers']:review.append({'Field':name,'Review':'Special markers','Details':f'{item["potential_missing_markers"]:,} NA-like strings retained as literal values; review before nullifying.'})
        if 0<item['numeric_values']<present:review.append({'Field':name,'Review':'Mixed numeric/text values','Details':'Some nonblank values do not parse as finite numbers. This can be legitimate text; inspect before converting.'})
        if 0<item['recognized_dates']<present or any(c['role']=='date' for c in item['candidates']) and item['recognized_dates']<present:
            review.append({'Field':name,'Review':'Date recognition','Details':'Calendar meaning/format needs review. No time axis or date convention is assumed.'})
        if item['key_candidate'] or item['inferred_type']=='identifier':optional.append({'Field':name,'Review':'Possible identifier','Details':'Uniqueness or an identifier-like name is a technical clue, not proof of business identity.'})
        if numeric_status(item,report,info):usable.append({'Field':name,'Use':'Numeric description','Details':'Finite stored numbers; business units/meaning remain subject to review.'})
        elif item['inferred_type']=='category':usable.append({'Field':name,'Use':'Category counts','Details':'Group source records without inferring a business outcome.'})
        stats=item.get('statistics') or {}
        if stats and stats.get('p25') is not None and stats.get('p75') is not None:
            spread=stats['p75']-stats['p25']
            if spread>0 and (stats['min']<stats['p25']-1.5*spread or stats['max']>stats['p75']+1.5*spread):
                optional.append({'Field':name,'Review':'Unusual numeric range','Details':'Observed extremes lie beyond 1.5 IQR fences. These are screening signals, not confirmed errors.'})
    if report['exact_duplicate_rows']:review.insert(0,{'Field':'Whole table','Review':'Exact duplicate rows','Details':f'{report["exact_duplicate_rows"]:,} repeats retained. Confirm whether repeats are legitimate before deduplication.'})
    return review,optional,usable


def quality_overview(report,info):
    review,optional,usable=quality_findings(report,info)
    rows=report['rows']
    cells=report['rows']*len(report['columns']);missing=sum(c['missing'] for c in report['columns'])
    a,b,c=st.columns(3)
    a.metric('Missing cells',f'{missing:,}',help=f'{missing/cells:.1%} of cells are NULL or blank.' if cells else 'No cells.')
    b.metric('Exact duplicate rows',f'{report["exact_duplicate_rows"]:,}',help='Retained until you explicitly choose reversible deduplication.')
    c.metric('Columns ready to use',str(len(usable)),help='Numeric descriptions or category counts; not approval of business meanings.')
    with st.expander('How complete each column is',expanded=True):
        import plotly.graph_objects as go
        from . import palette,visuals
        columns=sorted(report['columns'],key=lambda c:c['missing'],reverse=True)[:30]
        if len(report['columns'])>30:st.caption('Showing the 30 fields with the most missing values. The complete field catalog remains available below.')
        rates=[(1-c['missing']/rows)*100 if rows else 0 for c in columns]
        figure=go.Figure(go.Bar(x=rates,y=[c['column'] for c in columns],orientation='h',
            marker_color=[visuals.MAIN if x==100 else visuals.WARNING for x in rates],
            hovertemplate='%{y}<br>%{x:.1f}% nonmissing<extra></extra>'))
        visuals.style(figure,'Completeness by field','Nonmissing cells (%)',None)
        figure.update_xaxes(range=[0,100],ticksuffix='%')
        figure.update_layout(height=min(850,max(260,len(columns)*25+100)))
        st.plotly_chart(palette.on_screen(figure),width='stretch',theme=None,key='quality-completeness')
        st.caption('Empty cells count as missing. A filled cell can still be wrong.')
    tabs=st.tabs([f'Look at these · {len(review)}',f'Worth knowing · {len(optional)}',f'Ready to use · {len(usable)}'])
    for tab,items,empty in zip(tabs,[review,optional,usable],['No signals of these parsing/missingness issues. Source accuracy still needs review.','No additional suggestions from these checks.','Review conversions or field roles to enable further calculations.']):
        with tab:
            if items:st.dataframe(pd.DataFrame(items),hide_index=True,width='stretch')
            else:st.caption(empty)
    st.caption('These checks only point things out. Nothing is changed or removed.')


@st.cache_data(max_entries=24,show_spinner=False)
def dataset_profile(directory,table,version):return Workspace(directory).profile(table)


def sheet_overlap_details(info):
    overlap=info.get('sheet_overlap')
    if not overlap or not overlap['distinct_rows_in_several_sheets']:return
    with st.expander('Rows that appear in more than one sheet'):
        a,b,c=st.columns(3)
        a.metric('Different rows in several sheets',f'{overlap["distinct_rows_in_several_sheets"]:,}')
        b.metric('Imported rows involved',f'{overlap["rows_involved"]:,}')
        c.metric('Copies beyond the first',f'{overlap["extra_copies"]:,}')
        st.caption(' · '.join(f'{sheet["name"]}: {sheet["rows"]:,} rows' for sheet in info.get('sheets',[])))
        st.write(f'First {len(overlap["examples"])} of these rows:')
        st.dataframe(pd.DataFrame([row|{'sheets':', '.join(row['sheets'])} for row in overlap['examples']]),hide_index=True,width='stretch')
        st.caption('Nothing was removed. Identical rows can be true repeat transactions, so check before deduplicating. '
                   f'To keep one copy of each row: in Check & clean, remove the sheet column and then deduplicate. That also removes the {overlap["duplicates_within_one_sheet"]:,} repeats that occur inside a single sheet.')


def dataset_overview(workspace,table,report=None,*,new=False):
    info=workspace.info(table)
    if not report:
        with st.spinner('Profiling every row of this dataset…'):report=dataset_profile(str(workspace.directory),table,info['current'])
    if not info.get('semantics',{}).get('reviewed'):
        from .ui_data import suggested_fixes
        from .ui_setup import setup_card
        with st.container(key='import-fixes'):suggested_fixes(workspace,table,automatic=True)
        setup_card(workspace,table,report)
    with st.container(border=True):
        st.subheader(info['source'].get('filename',table))
        st.caption(f'{info["rows"]:,} rows · {len(info["columns"]):,} columns · {report["exact_duplicate_rows"]:,} exact duplicate rows (kept)')
        for warning in info.get('import_warnings',[]):st.warning(warning)
        sheet_overlap_details(info)
        a,b,c=st.columns(3)
        if a.button('Open dashboard',key='ux-data-explore-'+table,width='stretch'):go('Overview',table=table)
        if b.button('Check & clean',key='ux-data-manual-'+table,width='stretch'):go('Quality & Preparation',table=table)
        if c.button('Automatic report',key='ux-data-auto-'+table,width='stretch'):go('Automatic Analysis',table=table)
        sample=Engine(workspace,table).records(0,size=10)
        st.dataframe(frame_of(sample).drop(columns=['_row_id'],errors='ignore'),hide_index=True,width='stretch')
        st.caption('The first 10 rows.')
        types=pd.DataFrame([{'Field':c['column'],'Detected type':c['inferred_type'],'Missing':c['missing'],'Missing %':round(100*c['missing']/report['rows'],1) if report['rows'] else 0} for c in report['columns']])
        with st.expander('Columns and file details'):
            st.dataframe(types,hide_index=True,width='stretch');st.caption('SHA-256 '+info['source']['sha256']);st.json(info['source'],expanded=False)


def explore_guidance(engine,report):
    numeric=[c['column'] for c in report['columns'] if numeric_status(c,report,engine.info)]
    categories=[c['column'] for c in report['columns'] if c['inferred_type']=='category' and 1<c['distinct']<=100]
    recommendations=[]
    if categories:recommendations.append(('Cross two fields','Pivot table','A table like in Excel, with totals and percentages.',{}))
    if categories:recommendations.append(('Compare groups','Ranked groups','Which groups are highest and lowest.',{'explore-groupby':engine.context.comparison or categories[0]}))
    if numeric:recommendations.append(('Understand a distribution','Numeric distribution','How the values of a number are spread.',{}))
    if engine.context.date_basis:recommendations.append(('Examine change over time','Calendar trend','How your measure develops from period to period.',{}))
    elif len(numeric)>1:recommendations.append(('Inspect a relationship','Numeric relationship','Whether two numbers move together.',{}))
    if not recommendations:recommendations.append(('Inspect underlying records','Records','Start with the actual source rows; no chart or business meaning is assumed.',{}))
    if categories:recommendations.append(('Understand concentration','Composition & Pareto','Shares and cumulative contribution with a full selected denominator.',{}))
    cols=st.columns(len(recommendations[:4]))
    for col,(title,target,reason,presets) in zip(cols,recommendations[:4]):
        with col.container(border=True,height='stretch',key='card-'+target.split()[0].lower()):
            st.write('**'+title+'**');st.caption(reason)
            if st.button('Open '+target,key='ux-recommend-'+target,width='stretch'):
                st.session_state.update(presets);st.session_state['explore-chart-type']=target;st.rerun()
