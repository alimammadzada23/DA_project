"""Shared visual system. Styling never changes data or widget behavior."""
SHELL = '''<style>
:root{--ip-bg:#0b1220;--ip-panel:#111c2d;--ip-border:#22334a;--ip-muted:#9db0c5;--ip-ink:#e8eff8;--ip-accent:#61d5c5;--ip-radius:12px;}
[data-testid="stAppViewContainer"]{background:var(--ip-bg);color:var(--ip-ink);}
[data-testid="stHeader"]{background:transparent;height:2.6rem;}
[data-testid="stAppDeployButton"]{display:none;}
.block-container{max-width:1480px;padding:1.4rem 2.2rem 4rem;}
h1{font-size:1.9rem!important;font-weight:680!important;letter-spacing:-.03em;line-height:1.2!important;}
h2{font-size:1.3rem!important;font-weight:620!important;letter-spacing:-.02em;}
h3{font-size:1.1rem!important;font-weight:620!important;letter-spacing:-.01em;}
p{line-height:1.55;}[data-testid="stCaptionContainer"]{color:var(--ip-muted);}

/* Page header: one title, one sentence. */
.ip-head{display:flex;align-items:baseline;flex-wrap:wrap;gap:4px 16px;padding:0 0 4px;}
.ip-head h1{margin:0!important;padding:0!important;}.ip-head p{margin:0;color:var(--ip-muted);font-size:15px;}
.ip-tag{border:1px solid #31544f;border-radius:20px;background:#14302f;color:#a3edda;padding:2px 10px;font-size:12px;}

/* Left panel. */
[data-testid="stSidebar"]{background:#0e1727;border-right:1px solid var(--ip-border);}
[data-testid="stSidebarHeader"]{height:2.4rem;padding-top:.4rem;}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"]{gap:.65rem;}
.brand{display:flex;align-items:center;gap:10px;margin:0 0 6px;}
.brand-mark{display:grid;place-items:center;width:32px;height:32px;border-radius:9px;background:linear-gradient(140deg,#61d5c5,#3f8ff0);color:#06231f;font-size:17px;font-weight:700;}
.brand-name{font-size:19px;font-weight:680;letter-spacing:-.02em;color:var(--ip-ink);}
.ip-side{font-size:12px;font-weight:620;color:#7f94ab;margin:12px 0 2px;padding-top:10px;border-top:1px solid var(--ip-border);}

/* The menu is a radio group drawn as a list, so keyboard and screen readers work as usual. */
.st-key-main-menu,.st-key-main-menu>div,.st-key-main-menu [data-testid="stRadio"]{width:100%!important;}
.st-key-main-menu [role="radiogroup"]{display:flex;flex-direction:column;gap:1px;width:100%;}
.st-key-main-menu [role="radiogroup"]>div{width:100%;position:relative;}
.st-key-main-menu [data-testid="stRadioOption"]{display:block;width:100%;margin:0;padding:5px 10px;border-radius:8px;cursor:pointer;transition:background .12s;}
.st-key-main-menu [data-testid="stRadioOption"]>div>div:not([data-testid="stMarkdownContainer"]){display:none;}
.st-key-main-menu [data-testid="stRadioOption"] p{font-size:14.5px;color:#c4d2e2;}
.st-key-main-menu [data-testid="stRadioOption"]:hover{background:#18253a;}
.st-key-main-menu [data-testid="stRadioOption"]:has(input:checked){background:#17393d;}
.st-key-main-menu [data-testid="stRadioOption"]:has(input:checked) p{color:#b8fbe9;font-weight:600;}
.st-key-main-menu [data-testid="stRadioOption"]:has(input:focus-visible){outline:2px solid #8cf0db;}
.st-key-main-menu [role="radiogroup"]>div:nth-child(4),.st-key-main-menu [role="radiogroup"]>div:nth-child(11){margin-top:13px;}
.st-key-main-menu [role="radiogroup"]>div:nth-child(4)::before,.st-key-main-menu [role="radiogroup"]>div:nth-child(11)::before{content:'';position:absolute;left:10px;right:10px;top:-7px;height:1px;background:var(--ip-border);}

/* Cards, metrics, buttons. */
[data-testid="stMetric"]{background:var(--ip-panel);border:1px solid var(--ip-border);border-radius:var(--ip-radius);padding:14px 18px;min-height:112px;}
[data-testid="stMetricLabel"]{color:var(--ip-muted);}[data-testid="stMetricValue"]{font-size:1.75rem!important;letter-spacing:-.03em;font-variant-numeric:tabular-nums;}
[data-testid="stButton"] button,[data-testid="stDownloadButton"] button,[data-testid="stPopover"] button{border-radius:9px;font-weight:550;transition:border-color .12s,background .12s;}
[data-testid="stButton"] button:hover,[data-testid="stDownloadButton"] button:hover{border-color:#68d7c6;}
button[kind^="primary"],button[kind^="primary"] p{color:#062a25!important;}
button:focus-visible,input:focus-visible{outline:2px solid #8cf0db!important;outline-offset:2px;}
[data-testid="stPlotlyChart"]{background:#0f1b2b;border:1px solid var(--ip-border);border-radius:var(--ip-radius);padding:6px;}
[data-testid="stDataFrame"]{border:1px solid var(--ip-border);border-radius:10px;}
[data-testid="stFileUploader"] section{border:1.5px dashed #3d6478;border-radius:var(--ip-radius);background:#10202f;}
[data-testid="stChatMessage"]{border:1px solid var(--ip-border);border-radius:var(--ip-radius);}
[data-testid="stExpander"] details{border-color:var(--ip-border);border-radius:10px;}
[data-baseweb="tab-list"]{gap:22px;}[data-baseweb="tab"] p{font-size:14.5px;}
.st-key-start-card,.st-key-setup-card,.st-key-highlights{background:var(--ip-panel);border-radius:var(--ip-radius);}
.st-key-setup-card{border-color:#2f6d68!important;}
.st-key-active-scope{border-bottom:1px solid var(--ip-border);padding-bottom:8px;}
.st-key-active-scope p{color:var(--ip-muted);font-size:14px;margin:0;}
.st-key-sql-box textarea{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:15px;line-height:1.55;}
.ip-col{display:flex;gap:8px;font-size:13px;color:#c9d6e5;padding:1px 0;overflow-wrap:anywhere;}.ip-col span{width:14px;text-align:center;color:#6fcfc0;flex:none;}
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p{font-size:13px;color:var(--ip-muted);}
.st-key-project-actions [data-testid="stElementContainer"]:has([data-project-unsaved]){display:none;}

/* Dialogs are drawn outside the page container, so they need the colours too. */
[role="dialog"],[role="dialog"] h1,[role="dialog"] h2,[role="dialog"] [data-testid="stMarkdownContainer"] p{color:var(--ip-ink);}
[role="dialog"] [data-testid="stForm"],[role="dialog"] [data-testid="stVerticalBlock"],[role="dialog"] [data-testid="stElementContainer"]{max-width:100%;box-sizing:border-box;}
.ip-find{border:1px solid var(--ip-border);border-left:3px solid #4d6b8c;border-radius:10px;background:var(--ip-panel);padding:10px 14px;margin:0 0 8px;}
.ip-find.important{border-left-color:#f1bc73;}.ip-find.critical{border-left-color:#ef8e9a;}
.ip-find b{font-size:13px;color:#a9bcd1;font-weight:600;}.ip-find div{font-size:15px;line-height:1.5;margin-top:2px;}.ip-find small{color:var(--ip-muted);font-size:13px;}

@media(max-width:900px){
.block-container{padding:1rem 1rem 3rem;}
[data-testid="stMain"] [data-testid="stHorizontalBlock"]{flex-wrap:wrap;gap:1rem;}
[data-testid="stMain"] [data-testid="stColumn"]{min-width:min(100%,240px)!important;flex:1 1 240px!important;}
}
@media(prefers-reduced-motion:reduce){*{transition:none!important;}}
</style>'''
