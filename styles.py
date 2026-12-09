"""Global page styles shared by the About page and the engine."""

GLOBAL_CSS = """<style>
header[data-testid="stHeader"] {background:rgba(243,246,245,.94);}
.stMainBlockContainer {max-width:1320px;}
h1,h2,h3 {letter-spacing:-.045em;font-weight:700;}
[data-testid="stMetric"] {background:#ffffff;border:1px solid #dce4eb;border-radius:16px;padding:20px 24px;}
[data-testid="stMetricLabel"] {color:#4a5366;}
[data-testid="stMetricValue"] {color:#173b47;font-variant-numeric:tabular-nums;}
[data-testid="stForm"] {background:#ffffffa8;border-radius:18px;padding:24px;border-color:#c6d9e7;}
[data-testid="stExpander"] {background:#ffffff;border-radius:16px;}
[data-testid="stVerticalBlockBorderWrapper"] > div {background:#ffffff;}
[class*="st-key-proposal_"] {background:#ffffff;border-radius:16px;}
button {transition:box-shadow .15s ease;}
button:hover {box-shadow:0 3px 12px #173b4715;}
button:focus-visible {outline:3px solid #6a9fc7;outline-offset:3px;}
.brand {display:flex;align-items:center;gap:12px;color:#173b47;font-size:17px;font-weight:800;letter-spacing:-.6px;}
.brand-mark {display:grid;place-items:center;width:40px;height:40px;border-radius:12px;background:#173b47;color:#d9ecfb;font-size:19px;}
.brand-label {font-family:Manrope,'Segoe UI',sans-serif;}
.brand-sub {margin-left:auto;font:10px ui-monospace,Consolas,monospace;letter-spacing:2px;color:#596a7a;text-transform:uppercase;}
.hero {position:relative;overflow:hidden;display:grid;grid-template-columns:1.6fr 1fr;align-items:center;gap:32px;padding:36px 40px;margin:24px 0;border-radius:22px;background:linear-gradient(115deg,#112536,#1b4149);border:1px solid #244957;}
.hero .eyebrow {color:#e4b48d;}
.eyebrow {font:11px ui-monospace,Consolas,monospace;letter-spacing:2px;color:#173b47;text-transform:uppercase;}
.hero h1 {font-family:Manrope,'Segoe UI',sans-serif;font-size:clamp(34px,4.3vw,58px);font-weight:800;letter-spacing:-.055em;line-height:1.04;margin:16px 0;color:#ffffff;}
.hero h1 span {font-weight:700;color:#e4b48d;}
.hero p {font-size:15px;color:#c6dcda;max-width:510px;line-height:1.65;margin:0;}
@media(max-width:760px) {.hero {grid-template-columns:1fr;padding:26px;gap:20px;} .brand-sub {display:none;} .brand {font-size:15px;}}
@media(prefers-reduced-motion:reduce) {[data-testid="stVerticalBlockBorderWrapper"] > div {background:#ffffff;}
button {transition:none;}}
</style>"""
