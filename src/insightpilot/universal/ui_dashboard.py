"""Dashboard: the main number, its trend, its groups and plain-language highlights, with click-to-filter controls."""
import hashlib
from html import escape

import plotly.graph_objects as go
import streamlit as st

from . import visuals
from .engine import Engine, Filter, frame_of
from .story import format_value, label


def number(value):
    return '–' if value is None else visuals.compact(value) if abs(value) >= 1e5 else format_value(value)


def quick_filters(engine, dimensions, key):
    """Up to four multi-select filters. Values come from the unfiltered selection, so a choice can always be undone."""
    usable = [d for d in dimensions][:4]
    if not usable: return engine
    chosen = []
    for column, name in zip(st.columns(len(usable)), usable):
        values = [r[0] for r in engine.categories(name)['rows']][:200]
        picked = column.multiselect(label(name).capitalize(), values, format_func=visuals.category_label, placeholder='All', key=f'dash-{key}-{name}')
        if picked: chosen.append(Filter(name, 'in', tuple(picked)))
    return Engine(engine.workspace, engine.table, [*engine.filters, *chosen], version=engine.info['current'], context=engine.context) if chosen else engine


def complete_periods(rows, grain):
    """Drop the first or last period when its observed dates do not cover it, so a change compares like with like."""
    frame = frame_of(rows)
    if grain == 'day' or frame.empty: return frame
    keep = [not (i in (0, len(frame) - 1) and visuals._edge_coverage(frame.iloc[i], grain)) for i in range(len(frame))]
    return frame[keep]


def period_label(value, grain):
    return f'{value:%Y}' if grain == 'year' else f'Q{(value.month - 1) // 3 + 1} {value:%Y}' if grain == 'quarter' else f'{value:%B %Y}' if grain == 'month' else f'{value:%d %B %Y}'


def highlights(engine, metric, trend, grain, groups, dimension):
    """Short factual sentences; every number is a query result shown on this page."""
    lines = []; bold = lambda text: f'<b>{escape(str(text))}</b>'
    if groups is not None and len(groups['rows']) > 1:
        rows = [r for r in groups['rows'] if r[1] is not None]
        if rows:
            top, low = rows[0], rows[-1]; name = visuals.category_label(top[0]); share = ''
            if metric.additive and all(r[1] >= 0 for r in rows):
                total = engine.metric(metric)['rows'][0][0]
                if total: share = f', {top[1] / total:.0%} of the total'
            lines.append(f'{bold(name)} has the highest {escape(metric.name.lower())} by {escape(label(dimension))}: {bold(number(top[1]))}{share}.')
            if low is not top and len(engine.categories(dimension)['rows']) == len(groups['rows']): lines.append(f'{bold(visuals.category_label(low[0]))} has the lowest: {bold(number(low[1]))}.')
    if trend is not None and len(trend) >= 2:
        valid = trend[trend.value.notna()]
        if len(valid) >= 2:
            peak = valid.loc[valid.value.idxmax()]; lines.append(f'The highest {grain} is {bold(period_label(peak.period, grain))} with {bold(number(peak.value))}.')
    return lines


def compact(figure, height=360):
    figure.update_layout(height=height, title={'font': {'size': 16}}, margin={'t': 58})
    return figure


def dashboard(engine, report, metric, scope, draw, evidence, dimensions):
    key = hashlib.sha256((str(engine.workspace.directory) + engine.info['current']).encode()).hexdigest()[:8]
    view = quick_filters(engine, dimensions, key)
    # Charts saved from this page must carry the filters chosen on it.
    st.session_state['_active-analysis'] = (view, metric)
    records = view.count()
    if not records: st.info('No rows match these filters. Remove one to see results again.'); return view
    grain = engine.context.time_grain; basis = engine.context.date_basis; dimension = engine.context.comparison
    result = view.metric(metric); value = result['rows'][0][0]
    trend = view.trend(basis, metric, grain) if basis else None
    whole = complete_periods(trend, grain) if trend else None
    cards = st.container(key='dash-numbers').columns(4)
    delta = helptext = None
    if whole is not None and len(whole) >= 2:
        last, before = whole.iloc[-1], whole.iloc[-2]
        if before.value and last.value == last.value: delta = f'{(last.value - before.value) / abs(before.value):+.1%} last {grain}'
        helptext = f'The change compares {period_label(last.period, grain)} with {period_label(before.period, grain)}, the last two complete periods.'
    cards[0].metric(metric.name, number(value), delta, height='stretch', help=helptext or metric.description)
    cards[1].metric('Selected rows', f'{records:,}', height='stretch', help=f'{engine.info["rows"]:,} rows in the dataset.')
    if metric.additive and metric.name != 'Records' and value is not None: cards[2].metric('Average per row', number(value / records), height='stretch')
    elif dimension: cards[2].metric(f'Different {label(dimension)}', f'{len(view.categories(dimension)["rows"]):,}', height='stretch')
    groups = view.groups(dimension, metric, 12) if dimension else None
    if groups and groups['rows']: cards[3].metric('Top ' + label(dimension), visuals.category_label(groups['rows'][0][0]), height='stretch', help=f'{metric.name}: {number(groups["rows"][0][1])}')
    lines = highlights(view, metric, whole, grain, groups, dimension)
    if lines:
        st.markdown('<div class="ip-facts">' + ''.join(f'<div>{line}</div>' for line in lines) + '</div>', unsafe_allow_html=True)
    left, right = st.columns([1.55, 1], gap='medium')
    with left:
        if trend and len(trend['rows']) >= 2: draw(compact(visuals.trend(trend, f'{metric.name} by {grain}', metric.units)), 'dash-trend-' + scope, result=trend)
        elif basis: st.info('Only one period is available. Choose a smaller time step in the left panel.')
        else: st.info('Choose a **Date** in the left panel to see how this changes over time.')
    with right:
        if groups: draw(compact(visuals.ranked(groups, f'{metric.name} by {label(dimension)}', metric.units)), 'dash-groups-' + scope, result=groups)
        else: st.info('Choose **Group by** in the left panel to compare categories.')
    others = [d for d in dimensions if d != dimension][:2]
    if others:
        for column, name in zip(st.columns(len(others), gap='medium'), others):
            with column:
                item = view.groups(name, metric, 10)
                draw(compact(share_chart(item, metric, name) if metric.additive and shareable(view, item, name) else visuals.ranked(item, f'{metric.name} by {label(name)}', metric.units), 320),
                     f'dash-{name}-{scope}', result=item)
    with st.expander('How the main number was calculated'): st.write(metric.description + '. ' + metric.limitations); evidence(result, key='dash-main')
    return view


def shareable(engine, item, name):
    values = [r[1] for r in item['rows']]
    return 2 <= len(values) <= 6 and all(v is not None and v >= 0 for v in values) and len(engine.categories(name)['rows']) == len(values)


def share_chart(item, metric, name):
    figure = go.Figure(go.Pie(labels=[visuals.category_label(r[0]) for r in item['rows']], values=[r[1] for r in item['rows']], hole=.62, sort=False,
                              marker={'colors': visuals.COLORS}, textinfo='percent', hovertemplate='<b>%{label}</b><br>%{value:,.4~g} ' + metric.units + '<br>%{percent}<extra></extra>'))
    visuals.style(figure, f'Share of {metric.name.lower()} by {label(name)}')
    figure.update_layout(legend={'orientation': 'v', 'yanchor': 'middle', 'y': .5, 'xanchor': 'left', 'x': 1.02})
    return figure
