"""Design system: CSS + small HTML components (all user text is escaped)."""
import html

import streamlit as st

CSS = """
<style>
:root{--ink:#111827;--muted:#6B7280;--line:#E5E7EB;--brand:#4F46E5;--card:#FFFFFF}
#MainMenu,footer,.stAppDeployButton,[data-testid="stDeployButton"]{display:none!important}
header[data-testid="stHeader"]{background:transparent}
.block-container{padding-top:1.6rem;padding-bottom:3rem;max-width:1320px}
html,body,[class*="css"]{font-feature-settings:"cv11","ss01"}
h1,h2,h3{letter-spacing:-.015em}
section[data-testid="stSidebar"]{background:#fff;border-right:1px solid var(--line)}
section[data-testid="stSidebar"] .block-container{padding-top:1rem}
.brand{display:flex;align-items:center;gap:10px;margin:2px 0 14px}
.brand .logo{width:34px;height:34px;border-radius:9px;background:linear-gradient(135deg,#4F46E5,#7C3AED);display:grid;place-items:center;color:#fff;font-weight:800}
.brand .t{font-weight:700;font-size:15px;line-height:1.1}.brand .s{font-size:11px;color:var(--muted)}
.kpi{min-height:96px;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 16px;height:100%}
.kpi .l{font-size:11px;color:var(--muted);text-transform:uppercase;letter-spacing:.06em;font-weight:600}
.kpi .v{font-size:28px;font-weight:700;color:var(--ink);line-height:1.2;margin-top:2px}
.kpi .s{font-size:12px;color:var(--muted);margin-top:2px}
.pill{display:inline-block;padding:2px 10px;border-radius:999px;font-size:12px;font-weight:600;margin-right:6px;white-space:nowrap}
.pill.green{background:#DCFCE7;color:#166534}.pill.amber{background:#FEF3C7;color:#92400E}
.pill.red{background:#FEE2E2;color:#991B1B}.pill.blue{background:#DBEAFE;color:#1E40AF}
.pill.violet{background:#EDE9FE;color:#5B21B6}.pill.gray{background:#F3F4F6;color:#374151}
.pagehead{margin:0 0 14px}.pagehead h1{font-size:26px;font-weight:700;margin:0;padding:0}
.pagehead p{color:var(--muted);margin:2px 0 0;font-size:14px}
.empty{text-align:center;padding:48px 16px;border:1px dashed #D1D5DB;border-radius:16px;background:#fff}
.empty .e{font-size:34px}.empty .h{font-weight:650;font-size:17px;margin-top:6px}.empty .p{color:var(--muted);font-size:14px;margin-top:4px}
.mail{background:#FAFAFB;border:1px solid var(--line);border-radius:12px;padding:16px 18px;white-space:pre-wrap;font-size:14px;line-height:1.55}
.meta{color:var(--muted);font-size:13px}
.flag{background:#FEF2F2;border:1px solid #FECACA;color:#991B1B;border-radius:10px;padding:8px 12px;font-size:13px;margin:4px 0}
.ok{background:#F0FDF4;border:1px solid #BBF7D0;color:#166534;border-radius:10px;padding:8px 12px;font-size:13px}
div[data-testid="stVerticalBlockBorderWrapper"]{border-radius:14px}
.stButton>button,.stDownloadButton>button{border-radius:10px;font-weight:600}
[data-testid="stTabs"] button{font-weight:600}

.topbar{display:flex;align-items:center;justify-content:space-between;margin:-6px 0 10px}
.topbar .r{display:flex;gap:6px;align-items:center}
.hero{background:linear-gradient(120deg,#4338CA 0%,#6D28D9 55%,#9333EA 100%);border-radius:20px;padding:26px 30px;color:#fff;display:flex;justify-content:space-between;align-items:center;gap:20px;box-shadow:0 10px 30px -12px rgba(79,70,229,.55)}
.hero .hi{opacity:.8;font-size:13px;font-weight:600;letter-spacing:.04em;text-transform:uppercase}
.hero h2{color:#fff;margin:4px 0 6px;font-size:28px;font-weight:750;padding:0}
.hero p{margin:0;opacity:.85;font-size:14px;max-width:620px}
.hero .big{background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.25);border-radius:16px;padding:14px 22px;text-align:center;min-width:150px}
.hero .big b{display:block;font-size:34px;line-height:1.1}.hero .big span{font-size:12px;opacity:.85}
.acard{display:flex;gap:12px;align-items:center;background:#fff;border:1px solid var(--line);border-radius:14px;padding:12px 14px;margin-bottom:8px}
.acard .ic{width:38px;height:38px;border-radius:10px;display:grid;place-items:center;font-size:18px;background:#EEF2FF}
.acard .tx{flex:1;font-weight:600;font-size:14px}.acard .sub{font-weight:400;color:var(--muted);font-size:12px}
.tl{border-left:2px solid #E5E7EB;margin-left:8px;padding-left:16px}
.tl .it{position:relative;margin:0 0 14px;font-size:13.5px}
.tl .it:before{content:"";position:absolute;left:-23px;top:5px;width:10px;height:10px;border-radius:50%;background:var(--brand);border:2px solid #fff;box-shadow:0 0 0 1px #C7D2FE}
.tl .when{color:var(--muted);font-size:12px}
.kcol{background:#EEF0F4;border-radius:14px;padding:10px;min-height:120px}
.kcol .kh{font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:.05em;color:#4B5563;margin:2px 4px 8px;display:flex;justify-content:space-between}
.kcard{background:#fff;border:1px solid var(--line);border-radius:11px;padding:10px 12px;margin-bottom:8px;box-shadow:0 1px 2px rgba(16,24,40,.04)}
.kcard .kt{font-weight:650;font-size:13.5px}.kcard .ks{color:var(--muted);font-size:12px;margin-top:3px;overflow:hidden;text-overflow:ellipsis}
.check{display:flex;gap:10px;align-items:center;padding:6px 0;font-size:14px}
.check .b{width:20px;height:20px;border-radius:50%;display:grid;place-items:center;font-size:12px;font-weight:700}
.check .b.y{background:#DCFCE7;color:#166534}.check .b.n{background:#F3F4F6;color:#9CA3AF}
.mailhead{border-bottom:1px solid var(--line);padding-bottom:8px;margin-bottom:10px;font-size:13px;color:#374151;line-height:1.7}
.mailhead b{display:inline-block;width:54px;color:var(--muted);font-weight:600}
.sec{font-size:12px;font-weight:700;color:#6B7280;text-transform:uppercase;letter-spacing:.06em;margin:18px 0 8px}
[data-testid="stSegmentedControl"] button{padding:8px 14px}
</style>
"""


def inject():
    st.markdown(CSS, unsafe_allow_html=True)


def esc(x) -> str:
    return html.escape(str(x if x is not None else ""))


def pill(text: str, tone: str = "gray") -> str:
    return f'<span class="pill {tone}">{esc(text)}</span>'


def score_tone(score) -> str:
    return "gray" if score is None else "green" if score >= 70 else "amber" if score >= 45 else "gray"


def kpi(col, label: str, value, sub: str = ""):
    col.markdown(f'<div class="kpi"><div class="l">{esc(label)}</div><div class="v">{esc(value)}</div><div class="s">{esc(sub)}</div></div>',
                 unsafe_allow_html=True)


def header(title: str, sub: str = ""):
    st.markdown(f'<div class="pagehead"><h1>{esc(title)}</h1><p>{esc(sub)}</p></div>', unsafe_allow_html=True)


def empty(icon: str, title: str, text: str):
    st.markdown(f'<div class="empty"><div class="e">{icon}</div><div class="h">{esc(title)}</div><div class="p">{esc(text)}</div></div>',
                unsafe_allow_html=True)


def ago(ts: str) -> str:
    from datetime import datetime, timezone
    try:
        s = (datetime.now(timezone.utc) - datetime.fromisoformat(ts)).total_seconds()
    except Exception:
        return ""
    return "just now" if s < 60 else f"{int(s // 60)}m ago" if s < 3600 else f"{int(s // 3600)}h ago" if s < 86400 else f"{int(s // 86400)}d ago"
