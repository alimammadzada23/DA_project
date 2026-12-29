"""One-step dataset setup: propose how each field is used, and apply what the person confirms.

The proposal comes from the profile of the values, plus a disclosed name hint that only chooses between
adding a number up and averaging it. Nothing is stored until `apply` is called from an explicit button.
"""
from dataclasses import asdict
import re

from .context import AnalysisContext
from .metrics import NUMERIC_ROLES, Metric, load_metrics, save_metric
from .profile import identifier_name
from .story import calendar_grain, label

DATE, ADD, AVERAGE, GROUP, IDENTIFIER, SKIP = 'Date', 'Number · add up', 'Number · average', 'Group', 'ID', 'Not used'
USES = [DATE, ADD, AVERAGE, GROUP, IDENTIFIER, SKIP]
# Values that are levels or rates: their sum has no meaning, so the average is suggested.
AVERAGE_HINTS = {'price', 'rate', 'ratio', 'discount', 'percent', 'percentage', 'pct', 'share', 'score', 'rating', 'age', 'temperature',
                 'temp', 'index', 'average', 'avg', 'mean', 'median', 'speed', 'height', 'width', 'length', 'depth', 'humidity', 'year'}
MAXIMUM_GROUP_LEVELS = 100


def words(name):
    return set(re.sub(r'[^a-z0-9]+', ' ', re.sub(r'([a-z])([A-Z])', r'\1 \2', str(name)).lower()).split())


def propose(report, info):
    """[{column, use, why}] for every field, and the main date or None."""
    rows = report['rows']; proposal = []; dates = []
    for item in report['columns']:
        name = item['column']; present = rows - item['missing']; role = info['roles'].get(name, 'unassigned')
        numeric = present and item['numeric_values'] == present
        if role != 'unassigned':
            use = (DATE if role == 'date' else (AVERAGE if words(name) & AVERAGE_HINTS else ADD) if role in NUMERIC_ROLES else
                   IDENTIFIER if role in ('identifier', 'transaction') else GROUP if item['distinct'] <= MAXIMUM_GROUP_LEVELS else SKIP)
            why = 'you set this before'
        elif not present: use, why = SKIP, 'empty'
        elif item['recognized_dates'] == present: use, why = DATE, 'every value is a date'
        elif item['distinct'] <= 1: use, why = SKIP, 'one single value'
        elif identifier_name(name) or item['inferred_type'] == 'identifier' or item['key_candidate'] and not numeric:
            use, why = IDENTIFIER, 'unique or ID-like values'
        elif numeric and item['distinct'] == 2: use, why = GROUP, 'only two values'
        elif numeric:
            average = bool(words(name) & AVERAGE_HINTS)
            use, why = (AVERAGE, 'the name suggests a level or rate') if average else (ADD, 'every value is a number')
        elif item['distinct'] <= MAXIMUM_GROUP_LEVELS: use, why = GROUP, f'{item["distinct"]:,} different values'
        else: use, why = SKIP, f'{item["distinct"]:,} different texts'
        if use == DATE: dates.append(name)
        proposal.append({'column': name, 'use': use, 'why': why})
    return proposal, dates[0] if dates else None


def measure_name(column, use):
    return ('Average ' if use == AVERAGE else 'Total ') + label(column)


def apply(workspace, table, report, uses, main_date=None, main_measure=None):
    """Store confirmed roles, one measure per number, and the starting date, group and measure."""
    info = workspace.info(table); columns = info['columns']
    unknown = set(uses.values()) - set(USES) | set(uses) - set(columns)
    if unknown: raise ValueError('Unknown field or use: ' + ', '.join(sorted(map(str, unknown))))
    if main_date is not None and uses.get(main_date) != DATE: raise ValueError('The main date must be a field used as a date.')
    roles = {}
    for column in columns:
        use = uses.get(column, SKIP); before = info['roles'].get(column, 'unassigned')
        keep = {DATE: before == 'date', ADD: before in NUMERIC_ROLES, AVERAGE: before in NUMERIC_ROLES, IDENTIFIER: before in ('identifier', 'transaction'),
                GROUP: before in ('category', 'status', 'geography', 'company', 'product', 'customer'), SKIP: False}[use]
        roles[column] = before if keep else {DATE: 'date', ADD: 'measure', AVERAGE: 'measure', GROUP: 'category', IDENTIFIER: 'identifier', SKIP: 'unassigned'}[use]
    semantics = info.get('semantics', {})
    purposes = {c: semantics.get('date_purposes', {}).get(c) or f'{label(c)} of each row, confirmed in quick setup' for c, use in uses.items() if use == DATE}
    grain = info['grain'] if info['grain'] and not info['grain'].startswith('Unconfirmed') else 'One row of ' + str(info['source'].get('filename', table))
    workspace.approve_semantics(table, roles, grain, units=semantics.get('units', {}), date_purposes=purposes, date_basis=main_date)
    existing = {m.name for m in load_metrics(workspace, table)}
    for column, use in uses.items():
        name = measure_name(column, use)
        if use not in (ADD, AVERAGE) or name in existing: continue
        function, verb = ('avg', 'Average') if use == AVERAGE else ('sum', 'Sum')
        save_metric(workspace, table, Metric(name, f'{function}("{column}")' if '"' not in column else f'{function}({column!r})', f'{verb} of {label(column)}',
                                             semantics.get('units', {}).get(column) or label(column), 'Missing values are left out.'))
    additive = [c for c, use in uses.items() if use == ADD]; averaged = [c for c, use in uses.items() if use == AVERAGE]
    measure = main_measure if main_measure else (measure_name(best_measure(report, additive), ADD) if additive else measure_name(averaged[0], AVERAGE) if averaged else 'Records')
    counts = {c['column']: c['distinct'] for c in report['columns']}
    groups = sorted((c for c, use in uses.items() if use == GROUP and counts[c] > 1), key=lambda c: (counts[c] < 3, counts[c] > 15, columns.index(c)))
    context = AnalysisContext(main_date, calendar_grain(report, main_date), groups[0] if groups else None)
    workspace.save_analysis_defaults(table, asdict(context), measure)
    return {'measure': measure, 'date': main_date, 'group': context.comparison}


def best_measure(report, columns):
    """The added-up number with the largest typical size: totals such as revenue outrank counts such as quantity."""
    medians = {c['column']: abs((c['statistics'] or {}).get('median') or 0) for c in report['columns']}
    return max(columns, key=lambda c: medians.get(c, 0))


def needed(info):
    return not info.get('semantics', {}).get('reviewed')
