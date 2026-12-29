"""Shared visual system for light and dark mode. Styling never changes data or widget behavior."""

LIGHT = {'bg': '#f4f6fb', 'panel': '#ffffff', 'border': '#dfe4ee', 'ink': '#121a2e', 'muted': '#55617a', 'accent': '#2f5bea', 'on-accent': '#ffffff', 'tint': '#e9eefd',
         'shadow': '0 1px 2px rgba(18,26,46,.05),0 6px 18px -8px rgba(18,26,46,.10)', 'lift': '0 2px 4px rgba(18,26,46,.06),0 14px 28px -10px rgba(18,26,46,.20)',
         'warn': '#e39a00', 'bad': '#dc3c3d', 'focus': '#2f5bea'}
DARK = {'bg': '#0d121d', 'panel': '#151c2b', 'border': '#263145', 'ink': '#e9edf7', 'muted': '#9ba8c1', 'accent': '#7c9dff', 'on-accent': '#0b1020', 'tint': '#1f2b4c',
        'shadow': 'none', 'lift': '0 10px 24px -10px rgba(0,0,0,.6)', 'warn': '#d28e05', 'bad': '#eb6263', 'focus': '#a9bfff'}

CSS = '''
[data-testid="stAppViewContainer"]{background:var(--ip-bg);color:var(--ip-ink);}
[data-testid="stHeader"]{background:transparent;height:2.6rem;}
[data-testid="stAppDeployButton"]{display:none;}
.block-container{max-width:1440px;padding:1.5rem 2.4rem 4rem;}
h1{font-size:2rem!important;font-weight:720!important;letter-spacing:-.032em;line-height:1.15!important;}
h2{font-size:1.35rem!important;font-weight:680!important;letter-spacing:-.022em;}
h3{font-size:1.12rem!important;font-weight:660!important;letter-spacing:-.014em;}
p{line-height:1.55;}[data-testid="stCaptionContainer"],[data-testid="stCaptionContainer"] p{color:var(--ip-muted);opacity:1;}

/* Page header: one title, one sentence below it. */
.ip-head{padding:0 0 10px;}
.ip-head h1{margin:0!important;padding:0!important;display:inline-block;}.ip-head p{margin:5px 0 0;color:var(--ip-muted);font-size:16px;max-width:70ch;}
.ip-tag{display:inline-block;vertical-align:.35em;margin-left:12px;border-radius:20px;background:var(--ip-tint);color:var(--ip-accent);padding:2px 11px;font-size:12.5px;font-weight:600;}

/* The left panel is the same deep navy in both modes. */
[data-testid="stSidebar"]{border-right:1px solid #1d294a;}
[data-testid="stSidebarHeader"]{height:2.4rem;padding-top:.4rem;}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"]{gap:.65rem;}
.brand{display:flex;align-items:center;gap:11px;margin:0 0 12px;}
.brand-mark{display:grid;place-items:center;width:34px;height:34px;border-radius:10px;background:#3f6bf5;}
.brand-mark svg{width:20px;height:20px;display:block;}
.brand-name{font-size:19px;font-weight:700;letter-spacing:-.025em;color:#fff;}
.ip-side{font-size:13px;font-weight:650;color:#e6ebf8;margin:14px 0 2px;padding-top:14px;border-top:1px solid #26345a;}
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p{font-size:13px;color:#a4b1cf;}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p{color:#a4b1cf;}

/* The menu is a radio group drawn as a list, so keyboard and screen readers work as usual. */
.st-key-main-menu,.st-key-main-menu>div,.st-key-main-menu [data-testid="stRadio"]{width:100%!important;}
.st-key-main-menu [role="radiogroup"]{display:flex;flex-direction:column;gap:2px;width:100%;}
.st-key-main-menu [role="radiogroup"]>div{width:100%;position:relative;}
.st-key-main-menu [data-testid="stRadioOption"]{display:block;width:100%;margin:0;padding:6px 11px;border-radius:9px;cursor:pointer;transition:background .14s;}
.st-key-main-menu [data-testid="stRadioOption"]>div>div:not([data-testid="stMarkdownContainer"]){display:none;}
.st-key-main-menu [data-testid="stRadioOption"] p{font-size:14.5px;color:#c3cde3;}
.st-key-main-menu [data-testid="stRadioOption"]:hover{background:#1a2647;}
.st-key-main-menu [data-testid="stRadioOption"]:has(input:checked){background:#2b4fc4;}
.st-key-main-menu [data-testid="stRadioOption"]:has(input:checked) p{color:#fff;font-weight:620;}
.st-key-main-menu [data-testid="stRadioOption"]:has(input:focus-visible){outline:2px solid #a9bfff;outline-offset:1px;}
.st-key-main-menu [role="radiogroup"]>div:nth-child(4),.st-key-main-menu [role="radiogroup"]>div:nth-child(11){margin-top:15px;}
.st-key-main-menu [role="radiogroup"]>div:nth-child(4)::before,.st-key-main-menu [role="radiogroup"]>div:nth-child(11)::before{content:'';position:absolute;left:11px;right:11px;top:-8px;height:1px;background:#26345a;}

/* Numbers, cards, buttons. */
[data-testid="stMetric"]{background:var(--ip-panel);border:1px solid var(--ip-border);border-radius:14px;box-shadow:var(--ip-shadow);padding:16px 18px;min-height:112px;}
[data-testid="stMetricLabel"]{color:var(--ip-muted);}[data-testid="stMetricValue"]{font-size:1.9rem!important;font-weight:700;letter-spacing:-.035em;}
:is([data-testid="stMetricLabel"],[data-testid="stMetricValue"]),:is([data-testid="stMetricLabel"],[data-testid="stMetricValue"]) :is(div,p){white-space:normal!important;overflow:visible!important;text-overflow:clip!important;overflow-wrap:break-word;}
[data-testid="stMetricValue"]{line-height:1.2;}
[data-testid="stButton"] button,[data-testid="stDownloadButton"] button,[data-testid="stPopover"] button{font-weight:570;transition:border-color .14s,background .14s,transform .08s;}
[data-testid="stMain"] [data-testid="stButton"] button:hover,[data-testid="stMain"] [data-testid="stDownloadButton"] button:hover{border-color:var(--ip-accent);}
[data-testid="stButton"] button:active,[data-testid="stDownloadButton"] button:active{transform:translateY(1px);}
[data-testid="stMain"] button[kind^="primary"],[data-testid="stMain"] button[kind^="primary"] p,[role="dialog"] button[kind^="primary"],[role="dialog"] button[kind^="primary"] p{color:var(--ip-on-accent)!important;}
[data-testid="stSidebar"] button[kind^="primary"],[data-testid="stSidebar"] button[kind^="primary"] p{color:#0b1020!important;}
button:focus-visible,input:focus-visible{outline:2px solid var(--ip-focus)!important;outline-offset:2px;}
[data-testid="stSidebar"] button:focus-visible{outline-color:#a9bfff!important;}
[data-testid="stPlotlyChart"]{background:var(--ip-panel);border-radius:14px;box-shadow:0 0 0 1px var(--ip-border),0 6px 18px -10px rgba(18,26,46,.16);overflow:hidden;}
[data-testid="stDataFrame"]{border-radius:10px;}
[data-testid="stFileUploader"] section{border:1.5px dashed var(--ip-accent);border-radius:14px;background:var(--ip-tint);}
[data-testid="stChatMessage"]{background:var(--ip-panel);border:1px solid var(--ip-border);border-radius:14px;}
[data-testid="stExpander"] details{border-color:var(--ip-border);border-radius:12px;}[data-testid="stMain"] [data-testid="stExpander"] details{background:var(--ip-panel);}
[data-baseweb="tab-list"]{gap:22px;}[data-baseweb="tab"] p{font-size:15px;}
.st-key-start-card,.st-key-setup-card{background:var(--ip-panel);border-radius:18px;border-color:var(--ip-border);box-shadow:var(--ip-shadow);padding:22px 24px;}
.st-key-setup-card{border-color:var(--ip-accent)!important;}
[class*="st-key-card-"],[class*="st-key-ux-project-"]{background:var(--ip-panel);border-color:var(--ip-border);border-radius:14px;box-shadow:var(--ip-shadow);}
.st-key-active-scope{border-bottom:1px solid var(--ip-border);padding-bottom:8px;}
.st-key-active-scope p{color:var(--ip-muted);font-size:14px;margin:0;}
.st-key-sql-box textarea{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:15px;line-height:1.55;}
.ip-col{display:flex;gap:8px;font-size:13px;color:var(--ip-ink);padding:1px 0;overflow-wrap:anywhere;}.ip-col span{width:14px;text-align:center;color:var(--ip-accent);flex:none;}
:is(.st-key-follow-mode,.st-key-page-top),[data-testid="stLayoutWrapper"]:has(>:is(.st-key-follow-mode,.st-key-page-top)){display:none;}
.st-key-project-actions [data-testid="stElementContainer"]:has([data-project-unsaved]){display:none;}

/* Dashboard: the four numbers share one height, and the first one leads. */
.st-key-dash-numbers [data-testid="stColumn"]:first-child [data-testid="stMetric"]{background:#2449c4;border-color:#2449c4;}
.st-key-dash-numbers [data-testid="stColumn"]:first-child :is([data-testid="stMetricLabel"],[data-testid="stMetricLabel"] p,[data-testid="stMetricValue"]){color:#fff;}
.st-key-dash-numbers [data-testid="stColumn"]:first-child [data-testid="stMetricDelta"]{background:rgba(255,255,255,.16)!important;color:#fff!important;}
.st-key-dash-numbers [data-testid="stColumn"]:first-child :is([data-testid="stMetricDelta"],[data-testid="stTooltipIcon"]) svg{color:#fff;}
.st-key-dash-numbers [data-testid="stColumn"]:first-child [data-testid="stTooltipIcon"] svg{stroke:#fff;}
.ip-facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px 28px;padding:6px 2px 16px;}
.ip-facts div{border-top:2px solid var(--ip-accent);padding:9px 0 0;font-size:15px;line-height:1.5;color:var(--ip-muted);}.ip-facts b{color:var(--ip-ink);font-weight:660;}

/* Home tiles: the whole card opens the page; its button keeps it reachable by keyboard. */
[class*="st-key-tile-"]{position:relative;background:var(--ip-panel);border-color:var(--ip-border)!important;border-radius:16px;box-shadow:var(--ip-shadow);padding:18px;transition:box-shadow .16s,border-color .16s,transform .16s;}
[class*="st-key-tile-"]:has(button):hover{border-color:var(--tile)!important;box-shadow:var(--ip-lift);transform:translateY(-2px);}
[class*="st-key-tile-"]:has(button:focus-visible){outline:2px solid var(--ip-focus);outline-offset:2px;}
[class*="st-key-tile-"] :is([data-testid="stElementContainer"],[data-testid="stButton"],[data-testid="stLayoutWrapper"]){position:static;}
[class*="st-key-tile-"] button{position:static;border:0!important;background:none!important;padding:0;min-height:0;justify-content:flex-start;width:auto;transform:none!important;}
[class*="st-key-tile-"] button p{color:var(--ip-accent);font-weight:620;font-size:14.5px;}
[class*="st-key-tile-"] button::after{content:'';position:absolute;inset:0;border-radius:16px;}
[class*="st-key-tile-"] h4>span:first-child{display:flex;align-items:center;gap:12px;}
[class*="st-key-tile-"] h4{font-size:16.5px!important;font-weight:660!important;letter-spacing:-.012em;padding:0!important;margin:0!important;}
[class*="st-key-tile-"] h4 [role="img"]{flex:none;display:grid!important;place-items:center;line-height:1;width:38px;height:38px;border-radius:11px;font-size:21px!important;color:#fff;background:var(--tile);}
[class*="st-key-tile-"] [data-testid="stHeaderActionElements"]{display:none;}
[class*="st-key-tile-"] [data-testid="stCaptionContainer"] p{font-size:14.5px;margin-top:6px;}
.st-key-tile-overview{--tile:#2f5bea;}.st-key-tile-explore{--tile:#d5541c;}.st-key-tile-sql{--tile:#00806a;}.st-key-tile-bi{--tile:#7a4fd8;}.st-key-tile-automatic{--tile:#c23a7e;}.st-key-tile-quality{--tile:#1d8a2f;}
.ip-steps{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:8px 32px;padding:14px 4px 18px;counter-reset:step;}
.ip-steps div{counter-increment:step;position:relative;padding-left:42px;color:var(--ip-muted);font-size:14.5px;line-height:1.5;}
.ip-steps b{display:block;color:var(--ip-ink);font-size:15.5px;font-weight:660;}
.ip-steps div::before{content:counter(step);position:absolute;left:0;top:1px;width:28px;height:28px;display:grid;place-items:center;border-radius:50%;border:1.5px solid var(--ip-accent);color:var(--ip-accent);font-weight:680;font-size:14px;}

/* Dialogs are drawn outside the page container, so they need the colours too. */
[role="dialog"],[role="dialog"] h1,[role="dialog"] h2,[role="dialog"] [data-testid="stMarkdownContainer"] p{color:var(--ip-ink);}
[role="dialog"] [data-testid="stForm"],[role="dialog"] [data-testid="stVerticalBlock"],[role="dialog"] [data-testid="stElementContainer"]{max-width:100%;box-sizing:border-box;}
.ip-find{border:1px solid var(--ip-border);border-radius:12px;background:var(--ip-panel);padding:12px 16px;margin:0 0 8px;}
.ip-find b{font-size:13px;color:var(--ip-muted);font-weight:650;}.ip-find b::before{content:'';display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--ip-muted);margin-right:8px;}
.ip-find.important b::before{background:var(--ip-warn);}.ip-find.critical b::before{background:var(--ip-bad);}
.ip-find div{font-size:15px;line-height:1.5;margin-top:3px;}.ip-find small{color:var(--ip-muted);font-size:13px;}

@media(max-width:900px){
.block-container{padding:3.2rem 1rem 3rem;}
[data-testid="stHeader"]{background:var(--ip-bg);height:3rem;}
[data-testid="stMain"] [data-testid="stHorizontalBlock"]{flex-wrap:wrap;gap:1rem;}
[data-testid="stMain"] [data-testid="stColumn"]{min-width:min(100%,240px)!important;flex:1 1 240px!important;}
.st-key-start-card,.st-key-setup-card{padding:16px;}
}
@media(prefers-reduced-motion:reduce){*{transition:none!important;}[class*="st-key-tile-"]:hover{transform:none!important;}}
'''

BRAND = ('<div class="brand"><span class="brand-mark"><svg viewBox="0 0 20 20" aria-hidden="true"><path d="M2.5 17V11h3v6zm5 0V8h3V17zm5 0v-7h3v7z" fill="#fff"/>'
         '<path d="M3 6.8 8.6 3.4l4.2 2.6 4.8-3.6" fill="none" stroke="#ffb48f" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg></span>'
         '<span class="brand-name">InsightPilot</span></div>')


def shell(dark=False):
    """The style sheet. Current browsers follow a switch of mode at once; older ones on the next click."""
    plain = ''.join(f'--ip-{name}:{value};' for name, value in (DARK if dark else LIGHT).items())
    live = ''.join(f'--ip-{name}:light-dark({value},{DARK[name]});' for name, value in LIGHT.items() if value.startswith('#'))
    return ('<style>:root{color-scheme:' + ('dark' if dark else 'light') + ';' + plain + '}@supports (color:light-dark(#000,#fff)){:root{' + live + '}}' + CSS + '</style>')


# Charts are drawn by Python, so a switch of mode in the browser asks for one refresh through a hidden button.
FOLLOW_MODE = '''<script>(()=>{
const mode=()=>{const app=document.querySelector('.stApp');return app?getComputedStyle(app).colorScheme:''};
if(window.insightpilotMode)return;
window.insightpilotMode=mode();
setInterval(()=>{const now=mode();if(!now||now===window.insightpilotMode)return;
const button=document.querySelector('.st-key-follow-mode button');if(!button)return;
window.insightpilotMode=now;document.documentElement.style.colorScheme=now;button.click()},400)})()</script>'''
