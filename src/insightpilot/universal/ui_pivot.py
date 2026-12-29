"""Pivot table: any measure by one or two fields, calculated over all selected rows."""
import pandas as pd
import streamlit as st

from . import visuals
from .engine import frame_of
from .metrics import Metric, load_metrics
from .profile import date_expression

MAXIMUM_ROWS, MAXIMUM_COLUMNS = 200, 40
DATE_PARTS = {'Year': ('year', '%Y'), 'Quarter': ('quarter', None), 'Month': ('month', '%Y-%m')}


def axis(engine, choice):
    """(SQL expression, label) for a field, or a calendar part of the reviewed date."""
    if choice in DATE_PARTS:
        part, form = DATE_PARTS[choice]; d = f"date_trunc('{part}',{date_expression(engine.context.date_basis)})"
        return f"strftime({d},'%Y')||'-Q'||quarter({d})" if form is None else f"strftime({d},'{form}')", choice
    return f'CAST({engine.column(choice)} AS VARCHAR)', choice


def calculate(engine, metric, rows, column=None):
    """(table with totals, result). Totals are recomputed from the rows, so averages stay correct."""
    expression, _ = metric.compile(engine.info['columns'], engine.info['roles'])
    row_sql, _ = axis(engine, rows); column_sql = axis(engine, column)[0] if column else 'NULL'
    result = engine.run(f'''SELECT __row AS r,__column AS c,{expression} AS value,GROUPING(__row) AS all_rows,GROUPING(__column) AS all_columns,count(*) AS records
        FROM (SELECT *,coalesce({row_sql},'Missing') AS __row,coalesce({column_sql},'{'Missing' if column else 'Value'}') AS __column FROM selected)
        GROUP BY CUBE(__row,__column) ORDER BY 1,2''', limit=50_000, method={'pivot': {'rows': rows, 'columns': column, 'metric': metric.formula}})
    data = frame_of(result); cells = data[(data.all_rows == 0) & (data.all_columns == 0)]
    if cells.r.nunique() > MAXIMUM_ROWS or column and cells.c.nunique() > MAXIMUM_COLUMNS or result['truncated']:
        raise ValueError(f'This pivot would have {cells.r.nunique():,} rows and {cells.c.nunique():,} columns. Choose fields with at most {MAXIMUM_ROWS} and {MAXIMUM_COLUMNS} different values, or add a filter.')
    by_row = data[(data.all_rows == 0) & (data.all_columns == 1)].set_index('r').value; by_column = data[(data.all_rows == 1) & (data.all_columns == 0)].set_index('c').value
    grand = data[(data.all_rows == 1) & (data.all_columns == 1)].value
    if column: table = cells.pivot(index='r', columns='c', values='value'); table['Total'] = by_row
    else: table = by_row.to_frame(metric.name)
    ordered = table.sort_index() if rows in DATE_PARTS else table.sort_values('Total' if column else metric.name, ascending=False)
    total = pd.DataFrame([{**by_column.to_dict(), 'Total': grand.iloc[0]} if column else {metric.name: grand.iloc[0]}], index=['Total'])
    return pd.concat([ordered, total[ordered.columns]]).astype(float), result


def pivot_view(engine, metric, scope, evidence, dimensions):
    fields = dimensions + (list(DATE_PARTS) if engine.context.date_basis else [])
    if not fields: st.info('A pivot table needs at least one group. Set how each field is used in **Check & clean**.'); return
    measures = [Metric('Records'), *load_metrics(engine.workspace, engine.table)]; names = [m.name for m in measures]
    a, b, c, d = st.columns(4)
    start = engine.context.comparison if engine.context.comparison in fields else fields[0]
    rows = a.selectbox('Rows', fields, index=fields.index(start), key='pivot-rows')
    columns = [None] + [f for f in fields if f != rows]; default = 'Quarter' if 'Quarter' in columns else columns[1] if len(columns) > 1 else None
    column = b.selectbox('Columns', columns, index=columns.index(default), format_func=lambda v: 'None' if v is None else v, key='pivot-columns')
    name = c.selectbox('Value', names, index=names.index(metric.name) if metric.name in names else 0, key='pivot-value')
    shown = d.selectbox('Show as', ['Value', '% of total', '% of row', '% of column'], key='pivot-show')
    chosen = measures[names.index(name)]
    table, result = calculate(engine, chosen, rows, column)
    if shown != 'Value':
        if not chosen.additive: st.info('Percentages need a number that can be added up. Showing values instead.')
        else:
            last = table.columns[-1]
            if shown == '% of total': table = table / table.loc['Total', last]
            elif shown == '% of row': table = table.div(table[last], axis=0)
            else: table = table / table.loc['Total']
    percent = shown != 'Value' and chosen.additive
    inner = (table.index[:-1], table.columns[:-1] if column else table.columns)
    styled = table.style.format('{:.1%}' if percent else lambda v: '' if pd.isna(v) else f'{v:,.0f}' if abs(v) >= 100 or float(v).is_integer() else f'{v:,.2f}', na_rep='')
    low, high = table.loc[inner].min().min(), table.loc[inner].max().max()
    if pd.notna(low) and high > low: styled = styled.map(lambda v: '' if pd.isna(v) else f'background-color: rgba(103,224,205,{.05 + .45 * (v - low) / (high - low):.2f})', subset=inner)
    st.dataframe(styled, width='stretch', height=min(620, 38 + 35 * len(table)))
    st.caption('Darker cells are larger. Totals are calculated from the rows themselves, so averages and rates stay correct.')
    st.download_button('Download pivot (CSV)', table.rename_axis(rows).to_csv(), file_name='pivot.csv', mime='text/csv', on_click='ignore', key='pivot-csv')
    evidence(result, key='pivot')
