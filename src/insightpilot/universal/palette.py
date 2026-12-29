"""Chart colours for light and dark mode.

Every chart is built and saved in the light colours below, so reports and downloads look right on white.
`themed` recolours a finished figure for the mode on screen; it never touches the plotted data.
The eight series colours were checked for colour-blind safety and contrast on both surfaces.
"""
import re

SERIES = ['#2f5bea', '#f0692a', '#00a88a', '#e39a00', '#d6478f', '#1d8a2f', '#7a4fd8', '#e0453f']
SEQUENTIAL = ['#eef2fe', '#cddafb', '#a3baf6', '#7595f1', '#4a72ec', '#2a4fd0', '#1c3795']
# Surface and hover are one step off pure white, so real white (text on a dark cell) is never recoloured.
TOKENS = {'ink': '#1b2438', 'muted': '#5a667e', 'grid': '#e7ebf3', 'surface': '#fffffe', 'axis': '#c8d0df', 'soft': '#c2cee8', 'neutral': '#8492ab', 'hover': '#fefeff'}

_DARK_SERIES = ['#5b84f7', '#e76624', '#00a888', '#d28e05', '#e24d8b', '#0aac23', '#9887ef', '#eb6263']
_DARK_SEQUENTIAL = ['#1c2640', '#25386b', '#2f4b99', '#3d62cc', '#5b84f7', '#8eabfb', '#c5d3fe']
_DARK_TOKENS = {'ink': '#e9edf7', 'muted': '#9ba8c1', 'grid': '#263145', 'surface': '#151c2b', 'axis': '#3a4660', 'soft': '#3c4b6d', 'neutral': '#7887a4', 'hover': '#202a3e'}
DARK = dict(zip(SERIES, _DARK_SERIES)) | dict(zip(SEQUENTIAL, _DARK_SEQUENTIAL)) | {TOKENS[k]: _DARK_TOKENS[k] for k in TOKENS}

# Charts saved by earlier versions carry the old dark colours; each maps to the nearest new one.
LEGACY = {'#61d5c5': SERIES[2], '#67e0cd': SERIES[2], '#8ebaff': SERIES[0], '#f1bc73': SERIES[3], '#dca8ef': SERIES[6], '#ef8e9a': SERIES[7], '#a4c897': SERIES[5],
          '#e3eaf5': TOKENS['ink'], '#94a5bd': TOKENS['muted'], '#223340': TOKENS['grid'], '#0f1b2b': TOKENS['surface'], '#2c4256': TOKENS['axis'], '#16263a': TOKENS['hover'],
          '#3e5a74': TOKENS['soft'], '#4f6d8f': TOKENS['neutral'], '#afbbef': TOKENS['neutral'], '#899bad': TOKENS['neutral'], '#c9d4e5': TOKENS['ink'],
          'rgba(15,27,43,.75)': 'rgba(255,255,255,.8)'}
DARK_TRANSLUCENT = {'rgba(255,255,255,.8)': 'rgba(21,28,43,.8)', 'rgba(47,91,234,.10)': 'rgba(91,132,247,.14)'}

# Everything here holds values from the user's data, which may itself look like a colour code.
DATA_KEYS = {'x', 'y', 'z', 'labels', 'values', 'text', 'hovertext', 'customdata', 'name', 'ids', 'parents', 'ticktext', 'tickvals', 'categoryarray', 'hovertemplate', 'texttemplate',
             'q1', 'q3', 'median', 'lowerfence', 'upperfence', 'mean', 'base', 'measure', 'legendgroup', 'offsetgroup', 'template', 'meta', 'array', 'arrayminus'}
_COLOR = re.compile(r'#[0-9a-fA-F]{6}|rgba\([^)]*\)')


def _recolor(value, colors):
    if isinstance(value, dict): return {k: v if k in DATA_KEYS and not isinstance(v, dict) else _recolor(v, colors) for k, v in value.items()}
    if isinstance(value, (list, tuple)): return [_recolor(v, colors) for v in value]
    if isinstance(value, str) and _COLOR.fullmatch(value): return colors.get(value.lower(), value)
    return value


def themed(figure, dark=False):
    """A copy of the figure in the light or dark colours. Data, labels and layout stay the same."""
    import plotly.graph_objects as go
    content = figure.to_plotly_json(); layout = {k: v for k, v in content.get('layout', {}).items() if k != 'template'}
    parts = _recolor({'data': content['data'], 'layout': layout}, LEGACY)
    if dark: parts = _recolor(parts, DARK | DARK_TRANSLUCENT)
    parts['layout']['template'] = 'plotly_dark' if dark else 'plotly_white'
    return go.Figure(data=parts['data'], layout=parts['layout'])


def is_dark():
    """Whether the page is shown in dark mode. Unknown counts as light."""
    import streamlit as st
    return st.context.theme.type == 'dark'


def on_screen(figure): return themed(figure, is_dark())
