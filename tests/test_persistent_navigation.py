"""Expansion and routing must never mutate analytical selections or saved work."""
from streamlit.testing.v1 import AppTest
from test_universal_ui import app_workspace, open_page, APP


def widget(app,kind,label):
    return next(w for w in getattr(app,kind) if w.label==label)


def test_home_uses_the_requested_heading(app_workspace):
    app=open_page('Workspace Home')
    assert not app.exception
    html=' '.join(m.value for m in app.markdown)
    assert '<h1>Data Analysis</h1>' in html
    assert 'Good questions. Clear evidence.' not in html


def test_changing_page_keeps_filters_and_data(app_workspace):
    app=open_page('Explore')
    widget(app,'selectbox','Category filter 1').select('region').run(timeout=30)
    widget(app,'selectbox','Value 1').select('East').run(timeout=30)
    before=app_workspace.info('orders')
    for page in ('SQL Lab','BI Studio','Overview'):
        app.radio(key='universal-page').set_value(page).run(timeout=30)
        assert not app.exception and not app.error
        assert widget(app,'selectbox','Value 1').value=='East'
    assert any(m.label=='Selected rows' and m.value=='6' for m in app.metric)
    after=app_workspace.info('orders')
    assert after['current']==before['current'] and after['source']==before['source']
