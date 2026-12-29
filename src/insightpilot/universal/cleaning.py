"""Suggested fixes for a dataset, applied together as one new version that can be undone.

Suggestions reuse the automatic analysis' safe rules: only changes that one reading explains for at least 95% of a
column. Rows are never removed and missing values are never filled here.
"""
from . import auto_analysis as analysis

SAME_MEANING = ('batch', 'numeric', 'date', 'trim', 'nullify', 'nullify_many', 'number_format', 'boolean', 'deduplicate', 'fill_missing')
CHANGES = {'trim': 'Remove spaces around values', 'nullify_many': 'Treat as empty', 'number_format': 'Turn into numbers', 'boolean': 'Use one spelling for yes and no', 'date': 'Turn into dates'}

READABLE = {'NA-like markers and empty values become missing': 'these words mean there is no value', '%d': 'dd', '%m': 'mm', '%Y': 'yyyy', '%b': 'Mar', '%B': 'March', '%H': 'hh', '%M': 'mm', '%S': 'ss'}


def suggest(workspace, table):
    """([{column, change, rows, why, step}], [[column, issue, rows, action]]): fixes, and cases a person must decide."""
    worker = analysis.Analysis(workspace, table, workspace.info(table)['current'])
    with workspace.reading():
        _, facts, _ = worker.facts()
        plain = analysis.correction_steps(facts); formatted, decisions = analysis.format_steps(worker, facts, None, None, plain)
        fixes = []
        # Plain numbers and ISO dates stored as text already work everywhere, so converting them is not suggested.
        for step, rows, why in [*[s for s in plain if s[0]['kind'] in ('trim', 'nullify_many') or s[0].get('format')], *formatted]:
            step = dict(step); column = step.get('column') or step['columns'][0]; change = CHANGES[step['kind']]
            if step['kind'] == 'nullify_many':
                found = worker.run(f'''SELECT DISTINCT trim(CAST({analysis.quote(column)} AS VARCHAR)) AS v FROM selected
                    WHERE {analysis.absent_sql(column)} AND {analysis.quote(column)} IS NOT NULL ORDER BY 1''', f'Empty-like values in {column}')
                step['markers'] = [r[0] for r in found['rows']][:20]
                if step['markers'] in ([], ['']): continue       # blank text already counts as missing
                change += ': ' + ', '.join(repr(m) for m in step['markers'])
            for code, shown in READABLE.items(): why = why.replace(code, shown)
            fixes.append({'column': column, 'change': change, 'rows': rows, 'why': why, 'step': step})
        for name, f in facts.items():
            if f['type'] == 'ambiguous_date': decisions.append([name, 'dates where day and month cannot be told apart', f['slash_dates'], 'choose the format in Check & clean'])
    return fixes, decisions


def apply(workspace, table, steps):
    """One new version with these steps. The confirmed meaning of the fields is kept, because no field is renamed or removed."""
    if not steps: raise ValueError('Choose at least one fix.')
    return transform(workspace, table, {'kind': 'batch', 'reason': 'suggested fixes', 'steps': steps})


def transform(workspace, table, operation):
    before = workspace.info(table)
    version = workspace.transform(table, operation)
    after = workspace.info(table)
    if before.get('semantics', {}).get('reviewed') and operation['kind'] in SAME_MEANING and set(before['columns']) <= set(after['columns']):
        roles = {c: before['roles'].get(c, 'unassigned') for c in after['columns']}; meaning = before['semantics']
        workspace.approve_semantics(table, roles, before['grain'], units=meaning.get('units', {}), date_purposes=meaning.get('date_purposes', {}), date_basis=meaning.get('date_basis'))
        defaults = before.get('analysis_defaults')
        if defaults and defaults.get('version') == before['current']: workspace.save_analysis_defaults(table, defaults['context'], defaults['metric_name'])
    return version
