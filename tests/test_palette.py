"""Chart colours: light and dark versions show the same data, and saved charts from older versions are recoloured."""
import json

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from insightpilot.presentation import DARK, LIGHT, shell
from insightpilot.universal import palette, visuals


def example():
    figure = go.Figure(go.Bar(x=['#2f5bea', '#61D5C5', None], y=[1, 2, 3], marker_color=visuals.MAIN, text=['#2f5bea'] * 3, name='#2f5bea'))
    return visuals.style(figure, '#2f5bea by colour', 'x', 'y')


def test_dark_mode_changes_colours_and_never_the_data():
    source = example(); before = source.to_json(); dark = palette.themed(source, dark=True)
    assert source.to_json() == before      # the original is untouched
    assert dark.data[0].marker.color == palette.DARK[visuals.MAIN] and dark.layout.paper_bgcolor == palette.DARK[visuals.BACKGROUND]
    # Categories and titles that happen to look like colour codes stay exactly as they are.
    assert list(dark.data[0].x) == ['#2f5bea', '#61D5C5', None] and list(dark.data[0].text) == ['#2f5bea'] * 3
    assert dark.data[0].name == '#2f5bea' and dark.layout.title.text == '#2f5bea by colour'
    assert list(dark.data[0].y) == [1, 2, 3]


def test_light_version_equals_the_built_chart_and_dark_is_reversible_by_rebuilding():
    source = example(); light = palette.themed(source)
    assert light.data[0].marker.color == visuals.MAIN and light.layout.paper_bgcolor == visuals.BACKGROUND
    assert palette.themed(light).to_json() == light.to_json()


def test_charts_saved_by_older_versions_get_the_new_colours_after_a_json_round_trip():
    old = go.Figure(go.Bar(x=[1.5, 2.5], y=['a', 'b'], marker={'color': ['#67E0CD', '#EF8E9A']}), layout={'paper_bgcolor': '#0f1b2b', 'font': {'color': '#E3EAF5'}})
    restored = palette.themed(go.Figure(json.loads(old.to_json())))
    assert list(restored.data[0].marker.color) == [palette.SERIES[2], palette.SERIES[7]]
    assert restored.layout.paper_bgcolor == visuals.BACKGROUND and restored.layout.font.color == visuals.INK
    assert visuals.plotted_data(restored).equals(visuals.plotted_data(go.Figure(json.loads(old.to_json()))))


def test_heatmap_scale_runs_from_background_to_strong_in_both_modes():
    figure = visuals.style(px.imshow(pd.DataFrame([[1, 2], [3, 4]]), color_continuous_scale=visuals.SCALE), 'Heat')
    dark = palette.themed(figure, dark=True)
    assert [c for _, c in figure.layout.coloraxis.colorscale] == palette.SEQUENTIAL
    assert [c for _, c in dark.layout.coloraxis.colorscale] == [palette.DARK[c] for c in palette.SEQUENTIAL]


def luminance(color):
    parts = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = [p / 12.92 if p <= .04045 else ((p + .055) / 1.055) ** 2.4 for p in parts]
    return .2126 * r + .7152 * g + .0722 * b


def contrast(a, b):
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + .05) / (low + .05)


def test_text_is_readable_in_both_modes():
    for colors in (LIGHT, DARK):
        for text in ('ink', 'muted', 'accent'):
            for surface in ('bg', 'panel'): assert contrast(colors[text], colors[surface]) >= 4.5, (text, surface)
        assert contrast(colors['on-accent'], colors['accent']) >= 4.5
    assert contrast(visuals.MUTED, visuals.BACKGROUND) >= 4.5 and contrast(palette.DARK[visuals.MUTED], palette.DARK[visuals.BACKGROUND]) >= 4.5
    assert set(LIGHT) == set(DARK) and shell(True) != shell(False)
