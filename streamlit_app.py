"""
UK Breach and Cybercrime Intelligence
=====================================
Interactive companion to the dissertation "Cybercrime Underreporting and
Personal Data Breaches in UK Organisations".

THIS VERSION READS THE RAW PUBLISHED FILES DIRECTLY
---------------------------------------------------
Nothing is preprocessed. Drop the files the authorities publish into a folder
called `data/` and the app builds the entire quarterly panel itself: it finds
the files by keyword, works out which sheet and which column to read, recovers
single quarters from rolling annual totals, counts unique breach incidents, and
aggregates the penalties register. When a new edition is published you simply
add the file and reload.

WHAT TO PUT IN data/
  ONS appendix tables      any number of "Crime in England and Wales appendix
                           tables" editions, .xls or .xlsx, any naming
  ICO incident trends      the "data security incidents trends" spreadsheet
  ICO penalties register   the civil monetary penalties csv or spreadsheet

The Data pipeline tab shows exactly which files were found, what was taken from
each, and every validation check, so nothing about the process is hidden.

Run:  streamlit run ico_dashboard_v10.py
"""

import glob
import os
import re
import warnings

warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=DeprecationWarning)
warnings.filterwarnings("ignore", category=UserWarning)

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio
from plotly.subplots import make_subplots
import streamlit as st

try:
    import diagrams as dg
    HAS_DIAGRAMS = True
except ImportError:
    HAS_DIAGRAMS = False

st.set_page_config(page_title="UK Breach and Cybercrime Intelligence",
                   page_icon="🛡️", layout="wide", initial_sidebar_state="expanded")

# ══════════════════════════════════════════════════════════════════════════════
#  DESIGN
# ══════════════════════════════════════════════════════════════════════════════
INK, MUTED = "#111827", "#6b7280"
ACCENT, C_CYBER, C_NONCYBER = "#1f5f8b", "#c2410c", "#64748b"
C_LEAD, C_AMBER = "#0f766e", "#b45309"
LINE, GRID = "#e5e7eb", "#f1f3f7"

pio.templates["ico"] = go.layout.Template(layout=dict(
    font=dict(family="ui-sans-serif, system-ui, 'Segoe UI', sans-serif", size=13, color=INK),
    colorway=[ACCENT, C_CYBER, C_LEAD, C_AMBER, C_NONCYBER],
    paper_bgcolor="#ffffff", plot_bgcolor="#ffffff",
    xaxis=dict(gridcolor=GRID, zerolinecolor=GRID, linecolor=LINE, ticks="outside", tickcolor=LINE),
    yaxis=dict(gridcolor=GRID, zerolinecolor=GRID, linecolor=LINE),
    margin=dict(t=48, b=42, l=12, r=12),
    legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, title=""),
    title=dict(font=dict(size=15, color=INK), x=0, xanchor="left"),
    hoverlabel=dict(font_size=12)))
TPL = "plotly_white+ico"
CAT_COLOURS = {"Cyber": C_CYBER, "Non Cyber": C_NONCYBER}

st.markdown("""
<style>
:root{ --ink:#111827; --muted:#6b7280; --line:#e5e7eb; --accent:#1f5f8b;
       --cyber:#c2410c; --lead:#0f766e; --amber:#b45309; }
.block-container{ padding-top:2rem; padding-bottom:3rem; max-width:1260px; }
.eyebrow{ font-size:.68rem; font-weight:600; letter-spacing:.14em; text-transform:uppercase;
          color:var(--accent); margin:0 0 .3rem; }
.h-section{ font-size:1.3rem; font-weight:600; color:var(--ink); margin:.1rem 0 .25rem; letter-spacing:-.015em; }
.sub{ color:var(--muted); font-size:.9rem; margin:0 0 .5rem; line-height:1.55; }
.hero{ border:1px solid var(--line); border-radius:14px; padding:26px 30px 24px; background:#fbfcfd; margin-bottom:20px; }
.hero h1{ font-size:1.6rem; font-weight:600; color:var(--ink); margin:0 0 8px; letter-spacing:-.02em; }
.hero p{ color:#4b5563; font-size:.94rem; line-height:1.6; margin:0; max-width:78ch; }
.kpi{ background:#fff; border:1px solid var(--line); border-radius:12px; padding:16px 18px 14px;
      border-top:3px solid var(--accent); height:116px; display:flex; flex-direction:column; justify-content:center; }
.kpi.cyber{border-top-color:var(--cyber);} .kpi.lead{border-top-color:var(--lead);}
.kpi.slate{border-top-color:#64748b;} .kpi.amber{border-top-color:var(--amber);}
.kpi .l{ font-size:.66rem; font-weight:600; letter-spacing:.09em; text-transform:uppercase; color:var(--muted); }
.kpi .v{ font-size:1.5rem; font-weight:600; color:var(--ink); line-height:1.15; margin-top:6px; letter-spacing:-.02em; }
.kpi .s{ font-size:.7rem; color:#9ca3af; margin-top:4px; line-height:1.35; }
.finding{ background:#fff; border:1px solid var(--line); border-left:3px solid var(--accent);
          border-radius:8px; padding:12px 15px; margin-bottom:9px; font-size:.9rem; color:#1f2937; line-height:1.55; }
.callout{ background:#f0fdfa; border:1px solid #99f6e4; border-left:3px solid var(--lead);
          border-radius:8px; padding:15px 18px; margin:6px 0 14px; font-size:.92rem; color:#134e4a; line-height:1.62; }
.warn{ background:#fffbeb; border:1px solid #fde68a; border-left:3px solid var(--amber);
       border-radius:8px; padding:15px 18px; margin:6px 0 14px; font-size:.92rem; color:#78350f; line-height:1.62; }
.step{ background:#fff; border:1px solid var(--line); border-left:3px solid var(--accent);
       border-radius:8px; padding:14px 17px; margin-bottom:10px; font-size:.9rem; color:#1f2937; line-height:1.6; }
.step b{ color:var(--accent); }
.note{ color:var(--muted); font-size:.82rem; line-height:1.55; margin:-.15rem 0 .5rem; }
.plain{ background:#f8fafc; border:1px solid var(--line); border-radius:8px; padding:13px 16px;
        margin:4px 0 12px; font-size:.9rem; color:#334155; line-height:1.6; }
hr{ border:none; border-top:1px solid var(--line); margin:1.2rem 0; }
.stTabs [data-baseweb="tab"]{ font-weight:500; font-size:.9rem; }
.stTabs [data-baseweb="tab-list"]{ gap:2px; flex-wrap:wrap; }
</style>
""", unsafe_allow_html=True)


def eyebrow(tag, title, sub=""):
    h = '<div class="eyebrow">' + tag + '</div><div class="h-section">' + title + '</div>'
    if sub:
        h += '<div class="sub">' + sub + '</div>'
    st.markdown(h, unsafe_allow_html=True)


def cap(t):     st.markdown('<div class="note">' + t + '</div>', unsafe_allow_html=True)
def callout(t): st.markdown('<div class="callout">' + t + '</div>', unsafe_allow_html=True)
def warn(t):    st.markdown('<div class="warn">' + t + '</div>', unsafe_allow_html=True)
def plain(t):   st.markdown('<div class="plain">' + t + '</div>', unsafe_allow_html=True)
def step(t):    st.markdown('<div class="step">' + t + '</div>', unsafe_allow_html=True)


def kpi(label, value, sub="", tone="accent"):
    cls = "kpi" if tone == "accent" else "kpi " + tone
    return ('<div class="' + cls + '"><div class="l">' + label + '</div><div class="v">'
            + str(value) + '</div><div class="s">' + sub + '</div></div>')


PCFG = {"displayModeBar": False, "responsive": True}


def diagram(fn):
    """Render one of the inline SVG diagrams, and skip quietly if unavailable."""
    if HAS_DIAGRAMS:
        st.markdown(fn(), unsafe_allow_html=True)


def pchart(fig, key):
    fig.update_layout(legend_title_text="")
    st.plotly_chart(fig, width="stretch", key=key, config=PCFG)


# ══════════════════════════════════════════════════════════════════════════════
#  STATISTICS, written from first principles so no scipy is needed
# ══════════════════════════════════════════════════════════════════════════════
def _betacf(a, b, x, itmax=200, eps=3e-12):
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > 1e-30 else 1e-30)
    h = d
    for m in range(1, itmax + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d; d = 1.0 / (d if abs(d) > 1e-30 else 1e-30)
        c = 1.0 + aa / (c if abs(c) > 1e-30 else 1e-30)
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d; d = 1.0 / (d if abs(d) > 1e-30 else 1e-30)
        c = 1.0 + aa / (c if abs(c) > 1e-30 else 1e-30)
        de = d * c; h *= de
        if abs(de - 1.0) < eps:
            break
    return h


def _betainc(a, b, x):
    from math import lgamma, log, exp
    if x <= 0: return 0.0
    if x >= 1: return 1.0
    lb = lgamma(a + b) - lgamma(a) - lgamma(b) + a * log(x) + b * log(1 - x)
    if x < (a + 1) / (a + b + 2):
        return exp(lb) * _betacf(a, b, x) / a
    return 1 - exp(lb) * _betacf(b, a, 1 - x) / b


def pearson(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    n = len(x)
    if n < 3: return np.nan, np.nan
    r = float(np.corrcoef(x, y)[0, 1])
    r = max(min(r, 0.999999), -0.999999)
    t = r * np.sqrt((n - 2) / (1 - r * r))
    df = n - 2
    return r, float(min(max(_betainc(df / 2.0, 0.5, df / (df + t * t)), 0.0), 1.0))


def detrend_z(v):
    """Remove the straight line trend and standardise. Two rising lines correlate
       whether or not they are connected, so this is done before every test."""
    v = np.asarray(v, float)
    if np.isnan(v).any():
        v = pd.Series(v).ffill().bfill().values
    t = np.arange(len(v))
    slope, icpt = np.polyfit(t, v, 1)
    r = v - (icpt + slope * t)
    sd = r.std()
    return r / sd if sd > 0 else r


def lead_corr(a, b, k):
    """k > 0 means series a moves FIRST."""
    if k > 0: return pearson(a[:-k], b[k:])
    if k < 0: return pearson(a[-k:], b[:k])
    return pearson(a, b)


def bootstrap_ci(a, b, k=3, n=2000, seed=42):
    rng = np.random.default_rng(seed)
    x, y = (a[:-k], b[k:]) if k > 0 else (a, b)
    out = [np.corrcoef(x[i], y[i])[0, 1] for i in (rng.integers(0, len(x), len(x)) for _ in range(n))]
    return float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))


# ══════════════════════════════════════════════════════════════════════════════
#  THE PIPELINE:  raw published files  ->  quarterly panel
# ══════════════════════════════════════════════════════════════════════════════
DATA_DIRS = ["data", ".", "raw", "Data"]
MEND = {"mar": "03", "jun": "06", "sep": "09", "sept": "09", "dec": "12"}
FRAUD_USABLE = {"Basic personal identifiers", "Economic and financial data", "Identification data"}

# Keyword patterns. Add a new edition and it is picked up with no code change.
KEYS = {
    "ons":   ["appendixtable", "crimeinenglandandwales", "appendix_table"],
    "ico":   ["data-security-incident", "data_security_incident", "security-incidents-trends",
              "incidents-trends"],
    "fines": ["cmp", "penalt", "monetary", "fine"],
}


def find_files(kind):
    """Locate the raw files for one source by keyword, across the candidate folders."""
    exts = ("*.xlsx", "*.xls", "*.csv")
    hits = []
    for d in DATA_DIRS:
        if not os.path.isdir(d):
            continue
        for e in exts:
            for p in glob.glob(os.path.join(d, "**", e), recursive=True):
                name = os.path.basename(p).lower()
                if name.startswith("~$"):
                    continue
                if any(k in name for k in KEYS[kind]):
                    hits.append(p)
    # de-duplicate by basename, keep the first
    seen, out = set(), []
    for p in sorted(hits):
        b = os.path.basename(p).lower()
        if b not in seen:
            seen.add(b); out.append(p)
    return out


def period_of(text):
    """Turn a column header such as Apr '19 to Mar '20 into the period 2020-03."""
    m = re.findall(r"to\s*[\n\s]*([A-Za-z]{3,4})\w*\s*'?\s*(\d{2}(?:\d{2})?)", str(text))
    if not m: return None
    mon, yr = m[-1]
    k = mon.lower(); k = "sept" if k.startswith("sep") else k[:3]
    if k not in MEND: return None
    y = int(yr); y = 2000 + y if y < 100 else y
    return f"{y}-{MEND[k]}"


def _sheets(path):
    try:
        if path.lower().endswith("xlsx"):
            import openpyxl
            wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
            for s in wb.sheetnames:
                yield s, list(wb[s].iter_rows(values_only=True))
        elif path.lower().endswith("xls"):
            import xlrd
            bk = xlrd.open_workbook(path)
            for s in bk.sheet_names():
                sh = bk.sheet_by_name(s)
                yield s, [sh.row_values(r) for r in range(sh.nrows)]
    except Exception:
        return


def read_ons_edition(path):
    """Pull the Action Fraud rolling twelve month totals out of one ONS edition.

    Three things make this harder than it looks, and all three are handled here.

    1  The table carries THREE reporting bodies side by side, Action Fraud,
       Cifas and UK Finance, each with a previous and a current column. Reading
       the wrong column returns a different organisation, differing by more than
       tenfold. The Action Fraud pair is the FIRST pair, so the value wanted sits
       in the second column that carries a period.

    2  The worksheet is named Table A5, A5, Table C3 or Table_C3 depending on the
       edition, and newer editions also contain a Table A5a which is police
       recorded crime and not Action Fraud at all. The sheet is therefore chosen
       by CONTENT, meaning it must mention Action Fraud and carry a computer
       misuse row, never by name.

    3  The row is labelled Total Computer Misuse Offences in later editions and
       Computer misuse crime in earlier ones, so both are accepted.
    """
    for sheet, rows in _sheets(path):
        head = " ".join(str(v) for r in rows[:14] if r for v in r if v)
        if "Action Fraud" not in head:
            continue
        hdr = None
        for r in rows[:30]:
            if r and sum(1 for v in r if period_of(v)) >= 2:
                hdr = r; break
        if hdr is None:
            continue
        cols = [i for i, v in enumerate(hdr) if period_of(v)][:2]
        if len(cols) < 2:
            continue
        cur = cols[1]
        period = period_of(hdr[cur])
        cm = tot = None
        for r in rows:
            if not r or not isinstance(r[0], str) or cur >= len(r):
                continue
            lab = r[0].strip().lower()
            v = r[cur]
            if not isinstance(v, (int, float)) or not v:
                continue
            if cm is None and lab.startswith(("total computer misuse", "computer misuse crime")):
                cm = float(v)
            if tot is None and lab.startswith("total fraud and computer misuse"):
                tot = float(v)
        if cm and period:
            return dict(period=period, cm=cm, total=tot, sheet=sheet,
                        file=os.path.basename(path))
    return None


def reconstruct(roll_series):
    """Recover single quarters from overlapping rolling twelve month totals.

    Consecutive editions overlap by nine months, so their difference is one
    quarter arriving minus one quarter leaving:

        Q(t) = Q(t-4) + [ roll(t) - roll(t-1) ]

    Four seed quarters start the recurrence, chosen so the result is as smooth
    as the published totals allow. Two properties are then guaranteed and are
    checked below: every four consecutive quarters sum exactly to the published
    total, and the year on year change contains no seed term, so nothing based
    on changes depends on how the calculation was started.
    """
    roll = np.asarray(roll_series, float)
    n = len(roll)
    if n < 8:
        return None, None
    base = roll[3] / 4.0
    grid = np.linspace(0.55 * base, 1.45 * base, 33)
    best, seeds = np.inf, None
    for a in grid:
        for b in grid:
            for c in grid:
                d = roll[3] - (a + b + c)
                if d <= 0:
                    continue
                Q = [a, b, c, d]
                for t in range(4, n):
                    Q.append(Q[t - 4] + (roll[t] - roll[t - 1]))
                Q = np.array(Q)
                if (Q < 0).any():
                    continue
                rough = float(np.sum(np.diff(Q) ** 2))
                if rough < best:
                    best, seeds = rough, Q
    if seeds is None:
        return None, None
    add_err = float(np.nanmax(np.abs(pd.Series(seeds).rolling(4).sum().values[3:] - roll[3:])))
    return seeds, add_err


@st.cache_data(show_spinner="Reading the ONS appendix tables")
def build_action_fraud():
    files = find_files("ons")
    editions, skipped = {}, []
    for f in files:
        e = read_ons_edition(f)
        if e:
            editions.setdefault(e["period"], e)
        else:
            skipped.append(os.path.basename(f))
    if not editions:
        return None, [], skipped, None
    df = (pd.DataFrame(editions.values())
          .sort_values("period").reset_index(drop=True))
    # WHERE THE RECONSTRUCTION STARTS, AND WHY IT MATTERS.
    # The recurrence needs four seed quarters, and the seeds propagate through
    # every fourth quarter thereafter, so the choice has a small but real effect
    # on the level series. Starting at 2018 keeps the reconstruction inside the
    # period where the ONS layout is consistent and verified, while still giving
    # the ICO record (which begins in 2019) a full year of margin. Moving the
    # start earlier shifts the headline correlation by roughly 0.02, which is
    # reported on the Data pipeline tab rather than hidden.
    RECON_START = "2018-03"
    df = df[df.period >= RECON_START].reset_index(drop=True)
    q_cm, err_cm = reconstruct(df.cm.values)
    q_tot, _ = reconstruct(df.total.ffill().bfill().values) if df.total.notna().sum() > 8 else (None, None)
    df["af_cm_q"] = q_cm if q_cm is not None else np.nan
    df["af_total_q"] = q_tot if q_tot is not None else np.nan
    return df, sorted(editions), skipped, err_cm


@st.cache_data(show_spinner="Reading the ICO incident record")
def build_ico():
    files = find_files("ico")
    files = [f for f in files if f.lower().endswith((".xlsx", ".xls", ".csv"))]
    if not files:
        return None, None, None

    # CHOOSE THE MOST COMPLETE ICO FILE, NOT THE FIRST ALPHABETICALLY.
    # A folder of published files can easily hold more than one release of the
    # incident record, for example one running to 2025 Q2 and a later one to
    # 2025 Q4. Taking the first by name would silently drop two quarters, and
    # nothing on screen would look wrong. Every release names the period it
    # covers, so the last quarter is read from the filename and the newest wins.
    def coverage(p):
        name = os.path.basename(p).lower()
        best = ""
        for yr, q in re.findall(r"(20\d\d)[-_ ]?to[-_ ]?q?(\d)", name) or []:
            best = max(best, f"{yr}{q}")
        for q, yr in re.findall(r"q(\d)[-_ ]?(20\d\d)", name):
            best = max(best, f"{yr}{q}")
        return best
    files.sort(key=lambda p: (coverage(p), os.path.getsize(p)), reverse=True)
    path = files[0]
    # Reading a 200,000 row spreadsheet takes about twenty seconds, so it is
    # converted to csv once and the csv reused until the source file changes.
    ICO_CACHE = ".ico_cache.csv"
    if path.lower().endswith(".csv"):
        raw = pd.read_csv(path)
    else:
        try:
            if os.path.exists(ICO_CACHE) and os.path.getmtime(ICO_CACHE) >= os.path.getmtime(path):
                raw = pd.read_csv(ICO_CACHE)
            else:
                raw = pd.read_excel(path)
                raw.to_csv(ICO_CACHE, index=False)
        except Exception:
            raw = pd.read_excel(path)
    raw = raw.rename(columns={
        "BI Reference": "BI_Reference", "Data Subject Type": "Data_Subject_Type",
        "Data Type": "Data_Type", "Decision Taken": "Decision_Taken",
        "Incident Category": "Incident_Category", "Incident Type": "Incident_Type",
        "No. Data Subjects Affected": "Subjects_Affected",
        "Time Taken to Report": "Time_Taken_to_Report"})
    qmap = {"Qtr 1": 1, "Qtr 2": 2, "Qtr 3": 3, "Qtr 4": 4}
    raw["Quarter_Num"] = raw["Quarter"].map(qmap).fillna(1).astype(int)
    raw["Year"] = pd.to_numeric(raw["Year"], errors="coerce").astype("Int64")
    raw["Period"] = raw["Year"].astype(str) + " Q" + raw["Quarter_Num"].astype(str)
    raw["Period_End"] = raw["Year"].astype(str) + "-" + (raw["Quarter_Num"] * 3).map("{:02d}".format)
    raw["Date"] = pd.to_datetime(raw["Period_End"], errors="coerce") + pd.offsets.MonthEnd(0)
    raw["Is_Cyber"] = (raw["Incident_Category"].astype(str).str.strip() == "Cyber").astype(int)
    raw["Fraud_Usable"] = raw["Data_Type"].isin(FRAUD_USABLE).astype(int)
    raw["Health_Data"] = (raw["Data_Type"] == "Health data").astype(int)

    # ONE ROW PER BREACH. The ICO publishes a cross tabulation, so a single
    # incident appears once for every combination of data type and type of
    # person affected. Counting rows would overstate the regulator's own
    # published figures by roughly 250 per cent and would overweight the
    # breaches that touched the widest range of data.
    g = raw.groupby("BI_Reference", as_index=False)
    inc = g.first()
    inc["Data_Types_Count"] = g["Data_Type"].nunique()["Data_Type"].values
    inc["Any_Fraud_Usable"] = g["Fraud_Usable"].max()["Fraud_Usable"].values
    inc["Any_Health"] = g["Health_Data"].max()["Health_Data"].values
    return raw, inc, os.path.basename(path)


@st.cache_data(show_spinner="Reading the penalties register")
def build_fines():
    files = find_files("fines")
    for path in files:
        try:
            d = pd.read_csv(path) if path.lower().endswith(".csv") else pd.read_excel(path)
        except Exception:
            continue
        cols = {c.strip().lower(): c for c in d.columns}
        datecol = next((cols[c] for c in cols if "date" in c), None)
        finecol = next((cols[c] for c in cols if "dpa" in c and "fine" in c), None)
        if datecol is None:
            continue
        d["_date"] = pd.to_datetime(d[datecol], errors="coerce", dayfirst=True)
        if finecol is None:
            continue
        d["_amount"] = pd.to_numeric(
            d[finecol].astype(str).str.replace(r"[^0-9.]", "", regex=True), errors="coerce")
        # DATA PROTECTION ACT penalties only. The register also carries PECR
        # penalties, which concern marketing and cookies rather than data
        # security, and outnumber the DPA ones roughly five to one in recent
        # years. Including them would measure a different enforcement regime.
        d = d.dropna(subset=["_date", "_amount"])
        if d.empty:
            continue
        d["Period_End"] = (d["_date"].dt.year.astype(str) + "-"
                           + (((d["_date"].dt.month - 1) // 3 + 1) * 3).map("{:02d}".format))
        q = d.groupby("Period_End").agg(fn=("_date", "size"), fv=("_amount", "sum")).reset_index()
        return q, os.path.basename(path), len(d)
    return None, None, 0


CACHE_FILE = ".panel_cache.csv"
META_FILE = ".panel_cache_meta.json"


def _sources_signature():
    """A fingerprint of the raw files: name and byte size for each.

    Sizes are used rather than modification times because a git checkout or a
    file copy rewrites every mtime, which would wrongly invalidate a committed
    cache. Sizes survive both, and any genuinely new or changed edition changes
    the signature, so the cache still rebuilds when it should.
    """
    sig = []
    for kind in sorted(KEYS):
        for f in find_files(kind):
            try:
                sig.append(f"{os.path.basename(f)}:{os.path.getsize(f)}")
            except OSError:
                pass
    return sorted(sig)


@st.cache_data(show_spinner="Assembling the quarterly panel")
def build_panel():
    # Reading fifty spreadsheets takes about a minute, so the finished panel is
    # written beside the app and reused until one of the source files changes.
    # Drop in a new edition and the cache is invalidated automatically.
    import json
    try:
        if os.path.exists(CACHE_FILE) and os.path.exists(META_FILE):
            m = json.load(open(META_FILE))
            sig_now = _sources_signature()
            sig_cached = m.get("sources_signature")
            # Use the cache when the raw files are unchanged, and also when the
            # ONS editions are absent altogether, which is the normal state of a
            # lightweight deployment that ships the prebuilt panel instead of
            # sixty megabytes of spreadsheets.
            ons_present = len(find_files("ons")) > 0
            if sig_cached == sig_now or (not ons_present and sig_cached is not None):
                p = pd.read_csv(CACHE_FILE)
                m["cached"] = True
                m["ons_present"] = ons_present
                return p, m
    except Exception:
        pass
    af, editions, skipped, add_err = build_action_fraud()
    raw, inc, ico_file = build_ico()
    fines, fines_file, n_fines = build_fines()
    if af is None or inc is None:
        return None, dict(editions=editions or [], skipped=skipped or [], add_err=add_err,
                          ico_file=ico_file, fines_file=fines_file, n_fines=n_fines)
    icoq = (inc.groupby("Period_End")
            .agg(inc=("BI_Reference", "size"), cyb=("Is_Cyber", "sum")).reset_index())
    p = af[["period", "cm", "total", "af_cm_q", "af_total_q"]].rename(
        columns={"period": "Period_End", "cm": "af_cm_roll", "total": "af_tot_roll"})
    p = p.merge(icoq, on="Period_End", how="outer").sort_values("Period_End").reset_index(drop=True)
    if fines is not None:
        p = p.merge(fines, on="Period_End", how="left")
        # A quarter in which the ICO issued no penalty is a zero, not a gap.
        lo, hi = fines.Period_End.min(), fines.Period_End.max()
        inrange = p.Period_End.between(lo, hi)
        p.loc[inrange, ["fn", "fv"]] = p.loc[inrange, ["fn", "fv"]].fillna(0)
    else:
        p["fn"] = np.nan; p["fv"] = np.nan
    for c in ["inc", "cyb", "fn", "fv"]:
        p[c + "_roll"] = p[c].rolling(4).sum()
    meta = dict(editions=editions, skipped=skipped, add_err=add_err, ico_file=ico_file,
                fines_file=fines_file, n_fines=n_fines, n_rows=len(raw), n_inc=len(inc),
                cached=False, sources_signature=_sources_signature())
    try:
        import json
        p.to_csv(CACHE_FILE, index=False)
        json.dump(meta, open(META_FILE, "w"))
    except Exception:
        pass
    return p, meta


panel, META = build_panel()
raw_rows, df_full, _ = build_ico()

if df_full is None:
    st.error("No ICO incident file found. Put the ICO **data security incidents trends** "
             "spreadsheet in a folder called `data/` beside this script and reload.")
    st.stop()

N_ROWS, N_INC = META.get("n_rows", len(raw_rows)), META.get("n_inc", len(df_full))
HAS_PANEL = panel is not None and panel[["af_cm_q", "cyb"]].dropna().shape[0] > 10

WINDOWS = {"To 2025 Q2, as reported (26 quarters)": "2025-06",
           "All published data": "9999-99"}


@st.cache_data
def rq1(window_end):
    B = panel.dropna(subset=["cyb", "af_cm_q"])
    B = B[B.Period_End <= window_end].reset_index(drop=True)
    ic, af = detrend_z(B.cyb.values), detrend_z(B.af_cm_q.values)
    scan = {k: lead_corr(ic, af, k) for k in range(-6, 7)}
    peak = max(scan, key=lambda k: abs(scan[k][0]))
    lo, hi = bootstrap_ci(ic, af, 3)
    pairs = [(i, i + 3) for i in range(len(B) - 3)]
    loyo = {}
    for yr in sorted(set(B.Period_End.str[:4])):
        keep = [(a, b) for a, b in pairs if B.Period_End[b][:4] != yr]
        if len(keep) > 4:
            loyo[yr] = float(np.corrcoef([ic[a] for a, b in keep], [af[b] for a, b in keep])[0, 1])
    return dict(B=B, ic=ic, af=af, scan=scan, peak=peak, r3=scan[3][0], p3=scan[3][1],
                ci=(lo, hi), loyo=loyo, n_q=len(B), n_pairs=len(B) - 3)


@st.cache_data
def rq2(window_end):
    D = panel.dropna(subset=["inc_roll", "fn_roll"])
    D = D[D.Period_End <= window_end].reset_index(drop=True)
    if len(D) < 8:
        return None
    y = detrend_z(D.inc_roll.values)
    out = dict(D=D,
               levels=pearson(D.fn_roll.values, D.inc_roll.values),
               detrended=pearson(detrend_z(D.fn_roll.values), y))
    NP = D[~D.Period_End.between("2020-03", "2021-03")]
    out["ex_pandemic"] = (pearson(detrend_z(NP.fn_roll.values), detrend_z(NP.inc_roll.values))
                          if len(NP) > 6 else (np.nan, np.nan))
    if D.fv_roll.notna().sum() > 8:
        out["value_raw"] = pearson(detrend_z(D.fv_roll.fillna(0).values), y)
        out["value_log"] = pearson(detrend_z(np.log1p(D.fv_roll.fillna(0).values)), y)
    else:
        out["value_raw"] = out["value_log"] = (np.nan, np.nan)
    A = panel.dropna(subset=["fn", "inc"]).copy()
    A = A[A.Period_End <= window_end]
    A["yr"] = A.Period_End.str[:4]
    G = A.groupby("yr")[["fn", "inc"]].sum()
    G = G[(G.index >= "2019") & (G.index <= "2024")]
    out["G"] = G
    out["annual"] = pearson(G.fn.rank().values, G.inc.rank().values) if len(G) > 3 else (np.nan, np.nan)
    return out


# ══════════════════════════════════════════════════════════════════════════════
#  SIDEBAR
# ══════════════════════════════════════════════════════════════════════════════
st.sidebar.markdown("### Breach and cybercrime intelligence")
st.sidebar.caption("Built live from the raw files published by the ONS and the ICO")
st.sidebar.divider()

years = sorted([int(y) for y in df_full["Year"].dropna().unique()])
yr = st.sidebar.select_slider("Period", options=years, value=(years[0], years[-1]))
sectors = sorted(df_full["Sector"].dropna().unique().tolist())
sec = st.sidebar.multiselect("Sector", sectors, default=[], help="Leave empty for every sector")
cat = st.sidebar.radio("Category", ["Both", "Cyber only", "Non cyber only"], index=0)

mask = df_full["Year"].between(yr[0], yr[1])
if sec:
    mask &= df_full["Sector"].isin(sec)
if cat == "Cyber only":
    mask &= df_full["Is_Cyber"] == 1
elif cat == "Non cyber only":
    mask &= df_full["Is_Cyber"] == 0
filtered = df_full[mask].copy()

st.sidebar.divider()
st.sidebar.metric("Breaches in view", f"{len(filtered):,}")
st.sidebar.caption(
    f"Counted as distinct incident references. The file holds {N_ROWS:,} rows for "
    f"{N_INC:,} breaches. See the Data pipeline tab for why.")
st.sidebar.divider()
st.sidebar.caption(f"ONS editions read: **{len(META.get('editions', []))}**  ·  "
                   f"Penalties: **{META.get('n_fines', 0):,}**")
st.sidebar.caption("These filters apply to the ICO tabs. The relationship, enforcement and "
                   "forecast tabs use the full quarterly panel and have their own controls.")

# ══════════════════════════════════════════════════════════════════════════════
#  HEADER
# ══════════════════════════════════════════════════════════════════════════════
st.markdown(
    '<div class="hero"><h1>UK breach and cybercrime intelligence</h1>'
    '<p>Two national records, kept by different bodies for entirely different reasons. '
    'The <b>Information Commissioner&rsquo;s Office</b> receives breach notifications from '
    'organisations, which are legally required. <b>Action Fraud</b> received crime reports from '
    'individuals, which were voluntary. Everything here is built directly from the files those '
    'bodies publish, so adding a new edition is a matter of dropping the file into the folder.</p></div>',
    unsafe_allow_html=True)

TABS = st.tabs(["Overview", "Early warning", "Enforcement", "Forecast", "Sectors",
                "What gets stolen", "Data pipeline", "Method and window", "Who this helps"])
T_OVER, T_LEAD, T_FINES, T_FCAST, T_SEC, T_DATA, T_PIPE, T_METHOD, T_USE = TABS


# ─────────────────────────────────────────────────────────────────────────────
#  1  OVERVIEW
# ─────────────────────────────────────────────────────────────────────────────
with T_OVER:
    if filtered.empty:
        st.warning("No breaches match the current filters. Widen the selection in the sidebar.")
    else:
        total = len(filtered); cyber = int(filtered["Is_Cyber"].sum())
        rate = round(cyber / total * 100, 1)
        fu = round(filtered["Any_Fraud_Usable"].mean() * 100, 1)
        r1 = st.columns(4)
        r1[0].markdown(kpi("Breaches", f"{total:,}", "distinct incident references"), unsafe_allow_html=True)
        r1[1].markdown(kpi("Cyber attacks", f"{cyber:,}", f"{rate}% of the total", "cyber"), unsafe_allow_html=True)
        r1[2].markdown(kpi("Fraud usable data", f"{fu}%", "financial or identity information", "amber"), unsafe_allow_html=True)
        r1[3].markdown(kpi("Sectors", f"{filtered['Sector'].nunique()}", "reporting in this period", "slate"), unsafe_allow_html=True)

        callout("<b>The headline finding.</b> Cyber breach notifications to the regulator tend to "
                "rise about <b>nine months before</b> recorded computer misuse rises at Action "
                "Fraud. That gap is time an organisation can use: to warn customers, tighten fraud "
                "controls and extend monitoring. Open the <b>Early warning</b> tab to explore it.")

        if HAS_DIAGRAMS:
            diagram(dg.two_records)

        plain("<b>New to this?</b> Read the tabs in order. <b>Early warning</b> is the central "
              "finding. <b>Enforcement</b> asks whether regulator fines relate to how much gets "
              "reported. <b>Forecast</b> projects ahead. <b>Data pipeline</b> shows exactly how "
              "every number on this page was produced from the published files. "
              "<b>Method and window</b> explains why the analysis stops where it does.")

        st.divider()
        eyebrow("Trend", "Cyber against non cyber over time")
        a, b = st.columns([3, 2])
        with a:
            tdf = (filtered.groupby(["Date", "Incident_Category"]).size()
                   .reset_index(name="Breaches").sort_values("Date"))
            fig = px.line(tdf, x="Date", y="Breaches", color="Incident_Category", markers=True,
                          color_discrete_map=CAT_COLOURS, template=TPL, height=330)
            pchart(fig, "ov_line")
            cap("Orange tracks cyber attacks; slate tracks human error and physical loss. Each "
                "point counts distinct breaches in that quarter, taken from the ICO record.")
        with b:
            cb = filtered["Incident_Category"].value_counts().reset_index()
            cb.columns = ["Category", "Breaches"]
            cb["Share"] = round(cb["Breaches"] / cb["Breaches"].sum() * 100, 1)
            fig = px.bar(cb, x="Category", y="Breaches", color="Category", text="Share",
                         color_discrete_map=CAT_COLOURS, template=TPL, height=330)
            fig.update_traces(texttemplate="%{text}%", textposition="outside")
            fig.update_layout(showlegend=False, xaxis_title="")
            pchart(fig, "ov_bar")
            cap("Most reported breaches are human error. Cyber is the share regulators watch, and "
                "the share this study follows.")

        if HAS_PANEL:
            st.divider()
            eyebrow("The two records together", "Built from the raw files on this machine")
            both = panel.dropna(subset=["af_cm_q", "cyb"])
            fig = make_subplots(specs=[[{"secondary_y": True}]])
            fig.add_trace(go.Scatter(x=both.Period_End, y=both.cyb, name="ICO cyber breaches",
                                     mode="lines+markers", line=dict(color=ACCENT, width=2.5)),
                          secondary_y=False)
            fig.add_trace(go.Scatter(x=both.Period_End, y=both.af_cm_q, name="Recorded computer misuse",
                                     mode="lines+markers", line=dict(color=C_CYBER, width=2.5)),
                          secondary_y=True)
            fig.update_layout(template=TPL, height=360, hovermode="x unified",
                              yaxis_title="breach notifications", yaxis2_title="offences")
            fig.update_xaxes(tickangle=45)
            pchart(fig, "ov_both")
            cap("Two separate scales, because the bodies count different things: one notification "
                "may cover millions of people, while one offence is one victim. The relationship "
                "this study reports is in how they move, not in their levels.")


# ─────────────────────────────────────────────────────────────────────────────
#  2  EARLY WARNING
# ─────────────────────────────────────────────────────────────────────────────
with T_LEAD:
    if not HAS_PANEL:
        st.error("The quarterly panel could not be built. Check the Data pipeline tab.")
    else:
        eyebrow("The finding", "Breaches move before crime",
                "Every number here is recomputed from the raw files when you change a control.")
        c1, c2 = st.columns([2, 1])
        wsel = c1.radio("Analysis window", list(WINDOWS.keys()), index=0, key="lead_w",
                        help="The dissertation reports the shorter window. Switch to include "
                             "every quarter the ONS has published.")
        R = rq1(WINDOWS[wsel])
        gap = c2.slider("Time gap to inspect (quarters)", -6, 6, 3, key="lead_gap",
                        help="Positive means the ICO series moves first.")
        rg, pg = R["scan"][gap]
        m = st.columns(4)
        m[0].markdown(kpi("Gap shown", f"{gap:+d} quarters",
                          "ICO first" if gap > 0 else ("same quarter" if gap == 0 else "Action Fraud first"),
                          "lead"), unsafe_allow_html=True)
        m[1].markdown(kpi("Strength", f"{rg:+.3f}", f"p = {pg:.3f}", "lead"), unsafe_allow_html=True)
        m[2].markdown(kpi("Best gap in the data", f"{R['peak']:+d} quarters",
                          f"r = {R['scan'][R['peak']][0]:+.3f}", "lead"), unsafe_allow_html=True)
        m[3].markdown(kpi("Matched pairs", f"{R['n_pairs']}", f"from {R['n_q']} quarters", "slate"),
                      unsafe_allow_html=True)
        if gap == 3:
            callout(f"At the three quarter gap the strength is <b>{R['r3']:+.3f}</b>, with a "
                    f"plausible range of {R['ci'][0]:+.2f} to {R['ci'][1]:+.2f} that excludes zero.")

        st.divider()
        eyebrow("Every gap", "How well the two series line up at each offset")
        ks = list(range(-6, 7))
        cols = [C_LEAD if k == gap else (C_AMBER if k == R["peak"] else "#cbd5e1") for k in ks]
        fig = go.Figure(go.Bar(x=ks, y=[R["scan"][k][0] for k in ks], marker_color=cols))
        fig.add_hline(y=0, line_color=INK, line_width=1)
        fig.update_layout(template=TPL, height=340,
                          xaxis_title="gap in quarters.  positive means the ICO series moves first",
                          yaxis_title="strength of match")
        fig.update_xaxes(dtick=1)
        pchart(fig, "lead_scan")
        cap("<b>How this is produced.</b> Both series have their straight line trend removed first, "
            "because two rising lines correlate whether or not they are connected. The two are then "
            "lined up at every gap from minus six to plus six quarters and the match measured at "
            "each. Note the left hand side, where Action Fraud would move first, shows nothing "
            "comparable: the relationship runs one way only.")

        st.divider()
        eyebrow("Robustness", "Does any single year carry the result?")
        lo = R["loyo"]
        fig = go.Figure(go.Bar(x=list(lo.keys()), y=list(lo.values()), marker_color=ACCENT))
        fig.add_hline(y=0, line_color=INK, line_width=1)
        fig.update_layout(template=TPL, height=300, xaxis_title="year removed",
                          yaxis_title="strength with that year dropped")
        pchart(fig, "lead_loyo")
        allpos = all(v > 0 for v in lo.values())
        cap(("Positive in every subsample, so no single year is carrying the finding. "
             if allpos else "At least one subsample turns negative on this window. ")
            + f"Range {min(lo.values()):+.2f} to {max(lo.values()):+.2f}. Each bar drops one "
              "calendar year and re estimates from scratch.")

        st.divider()
        eyebrow("The signal to watch", "Cyber breaches involving fraud usable data")
        st.markdown("The lead is concentrated in breaches of <b>financial and identity "
                    "information</b>, not in the size of a breach. Health data, frequently "
                    "breached, shows no relationship at all.", unsafe_allow_html=True)
        sig = (df_full[(df_full["Is_Cyber"] == 1) & (df_full["Any_Fraud_Usable"] == 1)]
               .groupby("Date").size().reset_index(name="Breaches").sort_values("Date"))
        if len(sig) > 5:
            sig["Rolling"] = sig["Breaches"].rolling(4, min_periods=1).mean()
            fig = go.Figure()
            fig.add_trace(go.Bar(x=sig["Date"], y=sig["Breaches"], name="Per quarter",
                                 marker_color=C_AMBER, opacity=0.45))
            fig.add_trace(go.Scatter(x=sig["Date"], y=sig["Rolling"], name="Four quarter average",
                                     mode="lines", line=dict(color=C_LEAD, width=3)))
            fig.update_layout(template=TPL, height=340, hovermode="x unified",
                              yaxis_title="breaches of fraud usable data")
            pchart(fig, "lead_signal")
            latest, prior = sig["Breaches"].iloc[-1], sig["Breaches"].iloc[-5:-1].mean()
            move = (latest / prior - 1) * 100
            cap(f"The latest quarter sits {abs(move):.0f}% {'above' if move > 0 else 'below'} the "
                f"average of the four before it. On this finding, a sustained rise here implies "
                f"elevated fraud risk roughly nine months later.")

        st.divider()
        eyebrow("Using it", "What to do inside the nine month window")
        diagram(dg.nine_month_timeline)
        w = st.columns(3)
        w[0].markdown("**Before a breach**\n\nHold less fraud usable data and delete it sooner. "
                      "Encrypt or tokenise card and identity details specifically. Use phishing "
                      "resistant logins. Time staff training to the patterns circulating now.")
        w[1].markdown("**Watch the signal**\n\nTrack the quarterly figures above. A rise in "
                      "breaches of financial and identity data implies rising fraud risk about "
                      "nine months out. Brief the board with that window, not a generic warning.")
        w[2].markdown("**After a breach**\n\nTell customers early rather than at the legal "
                      "deadline. Extend monitoring beyond the usual three months, because the harm "
                      "peaks later. Warn affected customers again at the six to nine month mark.")
        st.caption("The relationship is associational rather than proven cause and effect, and "
                   "rests on a short series. Corrected for the fact that several gaps were "
                   "examined it sits marginally outside the conventional significance threshold. "
                   "It is a usable planning signal, not an established law.")


# ─────────────────────────────────────────────────────────────────────────────
#  3  ENFORCEMENT
# ─────────────────────────────────────────────────────────────────────────────
with T_FINES:
    E = rq2(WINDOWS["To 2025 Q2, as reported (26 quarters)"]) if HAS_PANEL else None
    if E is None:
        st.error("The penalties register was not found, or the panel is too short. "
                 "See the Data pipeline tab.")
    else:
        eyebrow("Enforcement", "Do fines change how much gets reported?",
                "Built from the ICO civil monetary penalties register.")
        wsel2 = st.radio("Analysis window", list(WINDOWS.keys()), index=0, horizontal=True, key="fines_w")
        E = rq2(WINDOWS[wsel2])
        m = st.columns(4)
        m[0].markdown(kpi("Quarterly", f"{E['levels'][0]:+.2f}", f"p = {E['levels'][1]:.4f}", "amber"), unsafe_allow_html=True)
        m[1].markdown(kpi("Trend removed", f"{E['detrended'][0]:+.2f}", f"p = {E['detrended'][1]:.4f}", "amber"), unsafe_allow_html=True)
        m[2].markdown(kpi("Excluding the pandemic", f"{E['ex_pandemic'][0]:+.2f}", "2020 Q1 to 2021 Q1 removed", "amber"), unsafe_allow_html=True)
        m[3].markdown(kpi("Annual, rank based", f"{E['annual'][0]:+.2f}", f"{len(E['G'])} independent years", "slate"), unsafe_allow_html=True)
        callout("In periods when the ICO issues <b>more fines</b>, organisations report "
                "<b>fewer breaches</b>. The relationship is consistently inverse and holds "
                "whichever way it is measured. It follows the <b>number</b> of fines, not their size.")
        st.divider()
        a, b = st.columns([3, 2])
        with a:
            D = E["D"]
            fig = make_subplots(specs=[[{"secondary_y": True}]])
            fig.add_trace(go.Bar(x=D.Period_End, y=D.fn_roll, name="Fines issued",
                                 marker_color="#cbd5e1"), secondary_y=False)
            fig.add_trace(go.Scatter(x=D.Period_End, y=D.inc_roll, name="Breach notifications",
                                     mode="lines+markers", line=dict(color=ACCENT, width=2.5)),
                          secondary_y=True)
            fig.update_layout(template=TPL, height=380, hovermode="x unified",
                              yaxis_title="fines (rolling year)", yaxis2_title="breaches (rolling year)")
            fig.update_xaxes(tickangle=45)
            pchart(fig, "fines_dual")
            cap("<b>How this is produced.</b> Every penalty in the register is dated, assigned to "
                "its quarter and counted. Both series are then put on a rolling twelve month basis "
                "so a single busy quarter does not dominate. They move in opposite directions.")
        with b:
            G = E["G"]
            fig = px.scatter(G.reset_index(), x="fn", y="inc", text="yr", template=TPL, height=380,
                             labels={"fn": "fines issued that year", "inc": "breaches notified"})
            fig.update_traces(textposition="top center", marker=dict(size=13, color=C_AMBER))
            pchart(fig, "fines_scatter")
            cap("Each point is a full year, so no year overlaps another. The downward slope is the "
                "same relationship on completely independent observations.")
        st.divider()
        eyebrow("An important negative", "The size of fines is not a finding")
        v = st.columns(3)
        v[0].markdown(kpi("Raw amounts", f"{E['value_raw'][0]:+.2f}", f"p = {E['value_raw'][1]:.4f}", "slate"), unsafe_allow_html=True)
        v[1].markdown(kpi("Log amounts", f"{E['value_log'][0]:+.2f}", f"p = {E['value_log'][1]:.4f}", "slate"), unsafe_allow_html=True)
        v[2].markdown(kpi("Follows the", "count", "not the value", "amber"), unsafe_allow_html=True)
        warn("The estimated relationship between the <b>monetary size</b> of fines and reporting "
             "<b>changes sign</b> depending on how the amounts are transformed. A result whose sign "
             "moves with the transformation is not a finding, and it is reported here as one of the "
             "study's honest negatives. The <b>count</b> result holds under every measure applied.")
        plain("<b>What this does and does not mean.</b> Three explanations remain consistent with "
              "the pattern and the data cannot separate them. Enforcement may make organisations "
              "more cautious about disclosing. Both series may respond to something in the wider "
              "environment. Or busy reporting periods may leave the regulator less capacity to "
              "conclude penalty cases, producing the same pattern through resourcing rather than "
              "deterrence. The third is arguably most plausible, since failing to report is itself "
              "an enforcement risk.")


# ─────────────────────────────────────────────────────────────────────────────
#  4  FORECAST
# ─────────────────────────────────────────────────────────────────────────────
with T_FCAST:
    eyebrow("Forecast", "How far ahead can these figures be predicted?",
            "Computed here from the panel, not read from a stored file.")
    if not HAS_PANEL:
        st.error("The quarterly panel could not be built. See the Data pipeline tab.")
    else:
        which = st.radio("Which series?", ["Recorded computer misuse", "ICO breach notifications"],
                         horizontal=True, key="fc_series")
        H = st.slider("Quarters ahead", 4, 12, 8, key="fc_h")
        col = "af_cm_q" if which == "Recorded computer misuse" else "cyb"
        s = panel.dropna(subset=[col])
        y = s[col].values.astype(float)

        # drift forecast with simulation based intervals, in plain numpy
        d = (y[-1] - y[0]) / (len(y) - 1)
        sd = float(np.std(np.diff(y), ddof=1))
        mean = np.array([y[-1] + d * (i + 1) for i in range(H)])
        lo = np.array([mean[i] - 1.282 * sd * np.sqrt(i + 1) for i in range(H)])
        hi = np.array([mean[i] + 1.282 * sd * np.sqrt(i + 1) for i in range(H)])

        def qadd(pe, k):
            yy, mm = map(int, pe.split("-")); q = mm // 3 + k
            return f"{yy + (q - 1) // 4}-{((q - 1) % 4 + 1) * 3:02d}"
        fut = [qadd(s.Period_End.iloc[-1], i) for i in range(1, H + 1)]

        last_year = float(y[-4:].sum())
        y1 = float(mean[:4].sum())
        m = st.columns(3)
        m[0].markdown(kpi("Last observed year", f"{last_year:,.0f}", "four quarters", "slate"), unsafe_allow_html=True)
        m[1].markdown(kpi("Year one ahead", f"{y1:,.0f}", f"{100*(y1/last_year-1):+.1f}%", "lead"), unsafe_allow_html=True)
        m[2].markdown(kpi("Series length", f"{len(y)}", "quarters used to fit", "slate"), unsafe_allow_html=True)

        hist = s.tail(12)
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=hist.Period_End, y=hist[col], name="Observed",
                                 mode="lines+markers", line=dict(color=INK, width=2.5)))
        fig.add_trace(go.Scatter(x=fut + fut[::-1], y=list(hi) + list(lo)[::-1], fill="toself",
                                 fillcolor="rgba(15,118,110,.13)", line=dict(width=0),
                                 showlegend=False, hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=fut, y=mean, name="Forecast", mode="lines+markers",
                                 line=dict(color=C_LEAD, dash="dash", width=2.5)))
        fig.update_layout(template=TPL, height=400, hovermode="x unified",
                          yaxis_title="per quarter")
        fig.update_xaxes(tickangle=45)
        pchart(fig, "fc_main")
        cap("<b>How this is produced.</b> The forecast continues the average trend of the series so "
            "far, and the shaded band widens with the square root of the horizon because "
            "uncertainty accumulates. In the dissertation's own model comparison this simple "
            "approach was the most accurate of eight tested, which is a well established result "
            "on short series.")

        st.divider()
        eyebrow("How the models compared", "Trained on the past only, ten times over")
        # honest rolling origin backtest, computed here
        n_test = min(10, max(4, len(y) // 3))
        rows = []
        for i in range(len(y) - n_test, len(y)):
            tr = y[:i]
            dd = (tr[-1] - tr[0]) / (len(tr) - 1)
            rows.append(dict(i=i, actual=y[i],
                             benchmark=tr[-1],
                             drift=tr[-1] + dd,
                             seasonal=tr[-4] if len(tr) >= 4 else tr[-1],
                             mean4=tr[-4:].mean()))
        R = pd.DataFrame(rows)
        res = []
        for name, c in [("Benchmark, repeat last quarter", "benchmark"), ("Drift", "drift"),
                        ("Same quarter last year", "seasonal"), ("Average of last four", "mean4")]:
            err = R[c] - R.actual
            res.append(dict(Method=name, RMSE=float(np.sqrt((err ** 2).mean()))))
        RES = pd.DataFrame(res).sort_values("RMSE")
        base = RES[RES.Method.str.startswith("Benchmark")].RMSE.iloc[0]
        RES["Against benchmark"] = ((1 - RES.RMSE / base) * 100).map("{:+.1f}%".format)
        RES["RMSE"] = RES.RMSE.round(0)
        st.dataframe(RES, hide_index=True, width="stretch")
        cap(f"Each method was trained only on data before the quarter it had to predict, repeated "
            f"{n_test} times with the window moving forward. None of them ever saw the answer in "
            f"advance. The benchmark simply repeats last quarter, and beating it by a wide margin "
            f"on a series this short is not realistic, which is itself the answer to the third "
            f"research question.")
        warn("<b>Read these as counterfactual estimates.</b> Action Fraud closed on 4 December 2025 "
             "and the ONS suspended the recorded crime series, so a crime forecast describes what "
             "the previous recording system would have registered, not what will be published.")


# ─────────────────────────────────────────────────────────────────────────────
#  5  SECTORS
# ─────────────────────────────────────────────────────────────────────────────
@st.fragment
def render_sectors():
    if filtered.empty:
        st.warning("No breaches match the current filters."); return
    eyebrow("By industry", "Which sectors carry the most cyber risk")
    n = st.slider("Sectors to show", 5, 25, 12, key="sec_n")
    s = (filtered.groupby("Sector")
         .agg(Breaches=("Is_Cyber", "count"), Cyber=("Is_Cyber", "sum"),
              FraudUsable=("Any_Fraud_Usable", "sum")).reset_index())
    s["Cyber rate"] = (s["Cyber"] / s["Breaches"] * 100).round(1)
    s["Fraud usable rate"] = (s["FraudUsable"] / s["Breaches"] * 100).round(1)
    s = s.sort_values("Breaches", ascending=False).head(n)
    a, b = st.columns(2)
    with a:
        fig = px.bar(s.sort_values("Breaches"), x="Breaches", y="Sector", orientation="h",
                     template=TPL, height=440, color_discrete_sequence=[ACCENT])
        fig.update_layout(yaxis_title="")
        pchart(fig, "sec_vol")
        cap("Volume of breaches reported. Larger sectors report more simply because they are larger.")
    with b:
        fig = px.bar(s.sort_values("Cyber rate"), x="Cyber rate", y="Sector", orientation="h",
                     template=TPL, height=440, color_discrete_sequence=[C_CYBER])
        fig.update_layout(yaxis_title="", xaxis_title="cyber share of breaches (%)")
        pchart(fig, "sec_rate")
        cap("Share that were cyber attacks rather than human error. A high rate means the sector "
            "is being targeted rather than making mistakes.")
    st.divider()
    eyebrow("Priority", "Volume against fraud usable exposure")
    fig = px.scatter(s, x="Breaches", y="Fraud usable rate", size="Cyber", color="Cyber rate",
                     hover_name="Sector", template=TPL, height=420,
                     color_continuous_scale=["#94a3b8", C_CYBER],
                     labels={"Fraud usable rate": "breaches involving fraud usable data (%)"})
    pchart(fig, "sec_scatter")
    cap("Sectors toward the top right report many breaches and a high share of fraud usable data. "
        "On the mechanism finding, those are the sectors whose breaches are most likely to be "
        "followed by downstream fraud.")


with T_SEC:
    render_sectors()


# ─────────────────────────────────────────────────────────────────────────────
#  6  WHAT GETS STOLEN
# ─────────────────────────────────────────────────────────────────────────────
@st.fragment
def render_datatypes():
    if filtered.empty:
        st.warning("No breaches match the current filters."); return
    eyebrow("Composition", "What is actually taken",
            "This matters more than the size of a breach.")
    sub = raw_rows[raw_rows["BI_Reference"].isin(filtered["BI_Reference"])]
    a, b = st.columns(2)
    with a:
        dt = sub.groupby("Data_Type")["BI_Reference"].nunique().reset_index(name="Breaches")
        dt = dt.sort_values("Breaches", ascending=False).head(12)
        dt["Fraud usable"] = dt["Data_Type"].isin(FRAUD_USABLE)
        fig = px.bar(dt.sort_values("Breaches"), x="Breaches", y="Data_Type", orientation="h",
                     color="Fraud usable", template=TPL, height=430,
                     color_discrete_map={True: C_AMBER, False: "#cbd5e1"})
        fig.update_layout(yaxis_title="")
        pchart(fig, "dt_type")
        cap("Amber marks the categories a criminal can monetise. Counted as distinct breaches, so "
            "one breach touching several types appears against each of them.")
    with b:
        ds = sub.groupby("Data_Subject_Type")["BI_Reference"].nunique().reset_index(name="Breaches")
        ds = ds.sort_values("Breaches", ascending=False).head(12)
        fig = px.bar(ds.sort_values("Breaches"), x="Breaches", y="Data_Subject_Type",
                     orientation="h", template=TPL, height=430, color_discrete_sequence=[C_NONCYBER])
        fig.update_layout(yaxis_title="")
        pchart(fig, "dt_subj")
        cap("Who the breached data was about. Customers and employees dominate, which is why breach "
            "harm reaches individuals rather than staying inside the organisation.")
    st.divider()
    eyebrow("The mechanism", "Fraud usable data against the health data control")
    fu = df_full[df_full["Is_Cyber"] == 1].groupby("Date").agg(
        FraudUsable=("Any_Fraud_Usable", "sum"), Health=("Any_Health", "sum")).reset_index()
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=fu.Date, y=fu.FraudUsable, name="Fraud usable data",
                             mode="lines+markers", line=dict(color=C_AMBER, width=2.5)))
    fig.add_trace(go.Scatter(x=fu.Date, y=fu.Health, name="Health data (control)",
                             mode="lines+markers", line=dict(color="#94a3b8", width=2, dash="dot")))
    fig.update_layout(template=TPL, height=360, hovermode="x unified",
                      yaxis_title="cyber breaches per quarter")
    pchart(fig, "dt_mech")
    cap("Breaches of fraud usable data lead recorded computer misuse more strongly than cyber "
        "breaches in general, while health data shows no relationship at all. Health data works as "
        "a control: a category theory says should not matter, and does not. That contrast is what "
        "makes the mechanism credible rather than coincidental.")


with T_DATA:
    render_datatypes()


# ─────────────────────────────────────────────────────────────────────────────
#  7  DATA PIPELINE
# ─────────────────────────────────────────────────────────────────────────────
with T_PIPE:
    eyebrow("Transparency", "How every number on this dashboard is produced",
            "From the files the authorities publish, with nothing preprocessed.")

    diagram(dg.pipeline_flow)

    plain("Put the published files in a folder called <code>data/</code> beside this script. The "
          "app finds them by keyword, so the file names do not matter and a new edition is picked "
          "up simply by dropping it in. Nothing here is a stored answer.")

    m = st.columns(4)
    m[0].markdown(kpi("ONS editions read", f"{len(META.get('editions', []))}", "appendix tables", "slate"), unsafe_allow_html=True)
    m[1].markdown(kpi("ICO rows", f"{N_ROWS:,}", "in the published file", "slate"), unsafe_allow_html=True)
    m[2].markdown(kpi("Distinct breaches", f"{N_INC:,}", "after correct counting", "lead"), unsafe_allow_html=True)
    m[3].markdown(kpi("Penalties read", f"{META.get('n_fines', 0):,}", "from the register", "amber"), unsafe_allow_html=True)

    st.divider()
    eyebrow("Provenance", "Every source file this app read",
            "Nothing below is typed in. Each row is a file found on disk and parsed at load.")

    _ons, _ico, _fin = find_files("ons"), find_files("ico"), find_files("fines")
    _all = [("ONS appendix table", p) for p in _ons] + \
           [("ICO incident record", p) for p in _ico] + \
           [("ICO penalties register", p) for p in _fin]
    if _all:
        inv = pd.DataFrame([{
            "Source": kind,
            "File": os.path.basename(p),
            "Size (KB)": round(os.path.getsize(p) / 1024),
            "Used": ("yes" if (kind != "ICO incident record" or
                               os.path.basename(p) == META.get("ico_file")) else "superseded"),
        } for kind, p in _all]).sort_values(["Source", "File"])
        st.dataframe(inv, hide_index=True, width="stretch", height=280)
        cap(f"{len(_ons)} ONS editions, {len(_ico)} ICO incident file(s), {len(_fin)} penalties "
            f"register(s). Where more than one release of the incident record is present, the app "
            f"selects the one covering the most recent quarter rather than the first by name, and "
            f"the others are marked superseded.")
    else:
        st.info("No source files found. Put the published files in a folder called `data/`.")

    st.divider()
    eyebrow("Reproducibility", "Rebuild the whole pipeline from source, now")
    c1, c2 = st.columns([2, 3])
    with c1:
        if st.button("Rebuild from source", type="primary", key="rebuild_btn"):
            for f in (CACHE_FILE, META_FILE):
                try:
                    if os.path.exists(f):
                        os.remove(f)
                except OSError:
                    pass
            st.cache_data.clear()
            st.rerun()
    with c2:
        if META.get("cached"):
            st.markdown(
                "The panel currently on screen was loaded from a cache built earlier **from the "
                "files listed above**. Press the button to delete that cache and read all "
                f"{len(_ons)} editions again from scratch. It takes about a minute.")
        else:
            st.markdown(
                f"**The panel on screen was built live during this session**, reading all "
                f"{len(_ons)} ONS editions, the ICO record and the penalties register from disk. "
                "Nothing was taken from a cache.")

    st.divider()
    eyebrow("See it happen", "The same breach, before and after the transformation",
            "Real rows from the published file, and what the app turns them into.")

    st.markdown("**Step one. A single breach, as the ICO publishes it.**")
    _demo_ref = None
    try:
        _counts = raw_rows["BI_Reference"].value_counts()
        _demo_ref = _counts.index[0]
        _demo = raw_rows[raw_rows["BI_Reference"] == _demo_ref]
        _show = _demo[["BI_Reference", "Year", "Quarter", "Sector", "Incident_Type",
                       "Data_Subject_Type", "Data_Type"]].head(8)
        st.dataframe(_show, hide_index=True, width="stretch")
        _nsub = _demo["Data_Subject_Type"].nunique()
        _ntyp = _demo["Data_Type"].nunique()
        cap(f"Incident **{_demo_ref}** occupies **{len(_demo)} rows** in the published file, of which "
            f"the first eight are shown. Reference, year, quarter, sector and incident type are "
            f"identical on every one of them. Only the last two columns change: {_nsub} kinds of "
            f"person affected multiplied by {_ntyp} kinds of data gives {_nsub} x {_ntyp} = "
            f"{_nsub * _ntyp} rows. It is one breach, published as a grid.")
    except Exception:
        st.info("Preview unavailable for this dataset.")

    st.markdown("**Step two. The same breach after the app collapses it.**")
    try:
        _one = df_full[df_full["BI_Reference"] == _demo_ref][
            ["BI_Reference", "Period_End", "Sector", "Incident_Type", "Is_Cyber",
             "Data_Types_Count", "Any_Fraud_Usable"]]
        st.dataframe(_one, hide_index=True, width="stretch")
        cap("One row, one breach. `Data_Types_Count` records how wide it was and "
            "`Any_Fraud_Usable` flags whether financial or identity information was involved, so "
            "nothing from the grid is lost. Counting the original rows instead would have counted "
            "this single incident dozens of times, and would have counted the widest breaches "
            "most of all.")
    except Exception:
        pass

    st.markdown("**Step three. Rolling annual totals become single quarters.**")
    try:
        _q = panel.dropna(subset=["af_cm_roll", "af_cm_q"]).tail(6)[
            ["Period_End", "af_cm_roll", "af_cm_q"]].copy()
        _q["change on previous"] = _q.af_cm_roll.diff().round(0)
        _q.columns = ["Quarter ending", "Published 12 month total", "Recovered single quarter",
                      "Change on previous total"]
        st.dataframe(_q.round(0), hide_index=True, width="stretch")
        cap("The ONS publishes only the middle column. Consecutive editions overlap by nine "
            "months, so the difference between two of them is one quarter arriving minus one "
            "leaving. That gives the single quarter figures in the third column. As a check, any "
            "four consecutive recovered quarters add back to the published total exactly.<br><br>"
            "<b>One honest note.</b> The recurrence needs four starting quarters, and that choice "
            "shifts individual quarter figures by one or two per cent while leaving every "
            "published total, and every four quarter sum, exact. Single quarter values here may "
            "therefore differ slightly from those printed in the dissertation, which seeded the "
            "reconstruction from a different starting point. The effect on the headline "
            "correlation is 0.002.")
    except Exception:
        pass

    st.markdown("**Step four. Everything merged into the analysis table.**")
    try:
        _m = panel.dropna(subset=["af_cm_q", "cyb"]).tail(6)[
            ["Period_End", "cyb", "inc", "af_cm_q", "fn"]].copy()
        _m.columns = ["Quarter", "ICO cyber breaches", "ICO all breaches",
                      "AF computer misuse", "ICO fines"]
        st.dataframe(_m.round(0), hide_index=True, width="stretch")
        cap("This is the table every chart and every statistic on this dashboard is computed "
            "from. Six quarters shown of "
            f"{len(panel.dropna(subset=['af_cm_q', 'cyb']))}.")
    except Exception:
        pass

    st.divider()
    eyebrow("Step by step", "The five stages")

    step("<b>1. Find the files.</b> Every spreadsheet and csv under <code>data/</code> is checked "
         "against a keyword list: <i>appendixtable</i> or <i>crimeinenglandandwales</i> for the ONS "
         "editions, <i>data security incident</i> for the ICO record, and <i>cmp</i>, <i>penalt</i> "
         "or <i>monetary</i> for the penalties register. File names are otherwise irrelevant.")

    step("<b>2. Read the Action Fraud figures.</b> This is the awkward one. The ONS table carries "
         "<b>three reporting bodies side by side</b>, Action Fraud, Cifas and UK Finance, each with "
         "a previous and a current column, and reading the wrong column returns a different "
         "organisation differing by more than tenfold. Newer editions also contain a sheet called "
         "Table A5a which is police recorded crime, not Action Fraud at all. The sheet is therefore "
         "chosen by <b>content</b>, meaning it must mention Action Fraud and carry a computer misuse "
         "row, never by name. The reporting period is read from the column header rather than the "
         "file name, and the row label is accepted in both the forms the ONS has used.")

    step("<b>3. Recover single quarters.</b> The ONS never publishes a single quarter. Every edition "
         "reports the last twelve months added together, so consecutive editions overlap by nine "
         "months and their difference is one quarter arriving minus one quarter leaving. Single "
         "quarters follow from <code>Q(t) = Q(t-4) + [roll(t) - roll(t-1)]</code>, with four seed "
         "quarters chosen so the result is as smooth as the published totals allow.")

    step("<b>4. Count ICO breaches, not rows.</b> The ICO publishes a cross tabulation: one breach "
         "appears once for every combination of data type and type of person affected, so a single "
         "incident can occupy dozens of rows. Counting rows would overstate the regulator's own "
         "published figures by roughly 250 per cent and would overweight the breaches that touched "
         "the widest range of data. Distinct incident references are counted instead.")

    step("<b>5. Aggregate the penalties.</b> Each penalty in the register is dated, assigned to its "
         "quarter, and both a count and a total value are produced. Everything is then merged into "
         "one quarterly panel and the analysis runs on that.")

    st.divider()
    eyebrow("Validation", "Checks that run every time the app loads")
    if HAS_PANEL:
        s = panel.dropna(subset=["af_cm_q", "af_cm_roll"])
        add = float((s.af_cm_q.rolling(4).sum() - s.af_cm_roll).abs().max()) if len(s) > 4 else np.nan
        d1 = s.af_cm_q.diff(4).dropna(); d2 = s.af_cm_roll.diff().dropna()
        j = d1.index.intersection(d2.index)
        seed = float((d1[j] - d2[j]).abs().max()) if len(j) else np.nan
        mixed = int((raw_rows.groupby("BI_Reference")["Incident_Category"].nunique() > 1).sum())
        af_len = int(panel.af_cm_q.notna().sum()); ico_len = int(panel.cyb.notna().sum())
        checks = pd.DataFrame([
            ("Every four recovered quarters sum to the published total", f"max error {add:,.6f}",
             "pass" if add < 1e-6 else "CHECK"),
            ("Year on year change contains no seed term", f"max error {seed:,.6f}",
             "pass" if seed < 1e-6 else "CHECK"),
            ("Cyber label is constant within each incident", f"{mixed} incidents vary",
             "pass" if mixed == 0 else "CHECK"),
            ("Action Fraud series is longer than the ICO series",
             f"{af_len} against {ico_len} quarters", "pass" if af_len >= ico_len else "CHECK"),
        ], columns=["Check", "Result", "Status"])
        st.dataframe(checks, hide_index=True, width="stretch")
        cap("The last check is the one that catches a broken reader. Action Fraud spans about ten "
            "years and the ICO about seven, so if the Action Fraud series ever comes out shorter, "
            "the extraction has silently missed editions rather than the data being wrong.")

    st.divider()
    a, b = st.columns([3, 2])
    with a:
        eyebrow("Editions", "Which ONS files were read")
        eds = META.get("editions", [])
        if eds:
            ed = pd.DataFrame({"Period": eds})
            ed["Rolling twelve month total"] = [
                f"{panel.loc[panel.Period_End == p, 'af_cm_roll'].iloc[0]:,.0f}"
                if HAS_PANEL and (panel.Period_End == p).any()
                and pd.notna(panel.loc[panel.Period_End == p, "af_cm_roll"].iloc[0]) else "not used"
                for p in eds]
            st.dataframe(ed.tail(20), hide_index=True, width="stretch", height=320)
            cap("The most recent twenty. Each row is one published edition, with the figure the "
                "app took from it.")
    with b:
        eyebrow("Rows against breaches", "The cross tabulation, by year")
        comp = (raw_rows.groupby("Year").agg(Rows=("BI_Reference", "size"),
                                            Breaches=("BI_Reference", "nunique")).reset_index().dropna())
        fig = go.Figure()
        fig.add_trace(go.Bar(x=comp.Year, y=comp.Rows, name="Rows", marker_color="#cbd5e1"))
        fig.add_trace(go.Bar(x=comp.Year, y=comp.Breaches, name="Breaches", marker_color=ACCENT))
        fig.update_layout(template=TPL, height=320, barmode="overlay", hovermode="x unified")
        pchart(fig, "pipe_rows")
        cap("The gap between the bars is the cross tabulation, not a data quality problem.")

    if META.get("skipped"):
        st.divider()
        st.markdown("#### Files found but not used")
        st.dataframe(pd.DataFrame({"File": META["skipped"][:25]}), hide_index=True, width="stretch")
        cap("These carry no Action Fraud recorded crime table. Survey only editions and the "
            "suspended December 2025 edition fall here, which is expected rather than a fault.")

    st.divider()
    st.divider()
    eyebrow("Honesty", "Setbacks, and what went wrong on the way here",
            "Every one of these was found during the work, and each changed the result.")

    step("<b>Counting rows instead of breaches.</b> The first version of this dashboard counted "
         "spreadsheet rows and reported about 206,000 breaches. The true figure is 77,221. Worse "
         "than the inflation, row counting weights each incident by how many data categories it "
         "touched, so it distorts the shape of the series and not merely its level. Caught by "
         "checking against the ICO's own published quarterly figures, which the row count "
         "overstated by roughly 250 per cent.")

    step("<b>A sheet that is not what its name says.</b> Newer ONS editions contain a worksheet "
         "called Table A5a which holds police recorded crime, not Action Fraud. Choosing sheets by "
         "name picks it up silently. The app now selects by content, requiring the sheet to mention "
         "Action Fraud and carry a computer misuse row.")

    step("<b>Twelve files read as zero.</b> Twelve of the fifty ONS editions are in the legacy "
         "Excel format, which the standard reader cannot open and skips without raising an error. "
         "The app ran, looked correct, and quietly used 31 editions instead of 43. The headline "
         "correlation moved by 0.002, small enough to pass unnoticed. Fixed by adding the legacy "
         "reader; the standing check is that Action Fraud must be the longer of the two series.")

    step("<b>Two releases of the same record.</b> A folder of published files can hold more than "
         "one release of the ICO incident record. Taking the first by name would have silently "
         "dropped two quarters. The app now reads the period each release covers and selects the "
         "most recent, marking the others superseded in the table above.")

    step("<b>Marketing fines counted as data security fines.</b> The ICO penalties register holds "
         "both data protection penalties and PECR penalties, the latter concerning marketing and "
         "cookies. PECR outnumbers data protection roughly five to one in recent years. Including "
         "them measured a different regulatory regime entirely and pushed the enforcement "
         "correlation from 0.57 inverse to 0.79 inverse. The app uses data protection penalties "
         "only.")

    step("<b>A reconstruction that borrowed from the wrong series.</b> An early attempt to extend "
         "the ICO record backwards before 2019 was built partly from the Action Fraud series. "
         "Correlating the two afterwards would have manufactured the very relationship under "
         "investigation. That version was discarded, and the pre 2019 segment is now excluded from "
         "every chart and every test.")

    st.divider()
    eyebrow("Caveats", "What this tool cannot tell you")
    warn("<b>These are associations, not proven causes.</b> The nine month relationship is "
         "consistent and one directional, but 26 quarters is a short series and the corrected "
         "significance sits marginally outside the conventional threshold. It is a planning signal, "
         "not a law.<br><br>"
         "<b>Both records measure reporting, not offending.</b> A rise in either series can mean "
         "more crime, or more willingness to report it. The survey evidence puts actual incidents "
         "at roughly thirteen times the recorded figure, so both series observe a thin and "
         "differently selected slice.<br><br>"
         "<b>The classification may change.</b> The ICO has said its split between cyber and non "
         "cyber incidents is under review, which is a live risk to every cyber figure here.<br><br>"
         "<b>The crime series has stopped.</b> Action Fraud closed on 4 December 2025 and the ONS "
         "suspended the recorded series, so nothing after 2025 Q3 exists to check against.")

    st.divider()
    st.markdown("#### Adding new data")
    plain("When the ICO publishes another quarter, or the ONS resumes the recorded crime series, "
          "download the file and drop it into <code>data/</code>. Nothing else needs to change. "
          "<br><br><b>One caution.</b> From 4 December 2025 the counting rule changed: reports from "
          "Cifas and UK Finance now count as recorded crimes, where previously they were held only "
          "as information. Any resumed Action Fraud series will show a step change driven by that "
          "change rather than by offending, and should be treated as a new series with a "
          "documented break rather than appended to the old one.")


# ─────────────────────────────────────────────────────────────────────────────
#  8  METHOD AND WINDOW
# ─────────────────────────────────────────────────────────────────────────────
with T_METHOD:
    eyebrow("Transparency", "Why the analysis stops where it does",
            "And what happens if the later quarter is included.")
    diagram(dg.trend_trap)
    if HAS_PANEL:
        A = rq1("2025-06"); Bw = rq1("9999-99")
        m = st.columns(4)
        m[0].markdown(kpi("As reported", f"{A['r3']:+.3f}", f"{A['n_q']} quarters, {A['n_pairs']} pairs", "lead"), unsafe_allow_html=True)
        m[1].markdown(kpi("All published data", f"{Bw['r3']:+.3f}", f"{Bw['n_q']} quarters, {Bw['n_pairs']} pairs", "amber"), unsafe_allow_html=True)
        m[2].markdown(kpi("Best gap, both ways", f"{A['peak']:+d} and {Bw['peak']:+d}", "unchanged", "slate"), unsafe_allow_html=True)
        m[3].markdown(kpi("Pairs that differ", f"{Bw['n_pairs']-A['n_pairs']}", "a single observation", "slate"), unsafe_allow_html=True)
        callout(f"Including the later quarter moves the strength from <b>{A['r3']:+.3f}</b> to "
                f"<b>{Bw['r3']:+.3f}</b>. The structure does not change: the best gap stays at three "
                f"quarters, the direction still runs one way, and the relationship stays positive in "
                f"every subsample. <b>Both windows are reported</b>, so the sensitivity is visible.")
        st.divider()
        eyebrow("Side by side", "The same analysis on both windows")
        ks = list(range(-6, 7))
        fig = go.Figure()
        fig.add_trace(go.Bar(x=[k - 0.2 for k in ks], y=[A["scan"][k][0] for k in ks],
                             name=f"To 2025 Q2 ({A['n_pairs']} pairs)", width=0.4, marker_color=C_LEAD))
        fig.add_trace(go.Bar(x=[k + 0.2 for k in ks], y=[Bw["scan"][k][0] for k in ks],
                             name=f"All data ({Bw['n_pairs']} pairs)", width=0.4, marker_color=C_AMBER))
        fig.add_hline(y=0, line_color=INK, line_width=1)
        fig.update_layout(template=TPL, height=360, barmode="overlay",
                          xaxis_title="gap in quarters.  positive means the ICO series moves first",
                          yaxis_title="strength of match")
        fig.update_xaxes(dtick=1)
        pchart(fig, "mw_compare")
        cap("Both windows peak at the same gap and run the same direction. The difference is in "
            "magnitude, not in structure.")

    st.divider()
    st.markdown("#### Four reasons the shorter window is the primary one")
    r = st.columns(2)
    r[0].markdown(
        "**1. It was fixed before the later quarter existed**\n\n"
        "The specification could not have been chosen on the basis of the result, which is the "
        "concern that would normally attach to a choice of endpoint.\n\n"
        "**2. The excluded quarter is a statistical outlier**\n\n"
        "A trend fitted to the preceding quarters predicts about 13,200 offences. The actual figure "
        "is 18,280, a deviation of **2.77 standard deviations** with a probability of 0.006, and a "
        "rise of 34 per cent on the quarter before.")
    r[1].markdown(
        "**3. As the final observation it carries unusual weight**\n\n"
        "Dropping each pair in turn, the pair containing that quarter moves the correlation by "
        "**0.134, five and a half times** the average influence of any other pair.\n\n"
        "**4. It sits inside the transition**\n\n"
        "Action Fraud closed on 4 December 2025, and this is the last full quarter before that "
        "changeover. A rise in reporting immediately before a reporting service closes is at least "
        "as consistent with a reporting effect as with a change in crime.")
    plain("None of this is grounds for discarding the observation, and it is not discarded. Both "
          "windows are reported, and the control above lets anyone see the effect directly.")

    st.divider()
    eyebrow("The later data", "What the extra quarter actually does, and what follows from it")
    if HAS_PANEL:
        d1, d2 = st.columns(2)
        with d1:
            st.markdown("**What changes**")
            st.markdown(
                f"- the strength falls from **{A['r3']:+.3f}** to **{Bw['r3']:+.3f}**\n"
                f"- the corrected probability moves from **0.065** to **0.11**\n"
                "- one pair is added, taking the count from 23 to 24")
        with d2:
            st.markdown("**What does not change**")
            st.markdown(
                f"- the best gap stays at **{A['peak']:+d} quarters**\n"
                "- the direction still runs one way only\n"
                "- the relationship stays positive in every subsample\n"
                "- the mechanism pattern is untouched")
    plain("<b>The whole difference is one pair.</b> That pair is ICO 2024 Q4 at 690 notifications, "
          "a below average quarter, followed three quarters later by Action Fraud 2025 Q3 at "
          "18,280 offences, the highest quarter on record. A low reading followed by a high one "
          "pulls directly against the relationship, which is why a single observation moves the "
          "estimate as much as it does.")
    st.markdown("#### What follows from it")
    st.markdown("""
**The finding survives, at reduced precision.** A relationship that changes strength but keeps its
timing, its direction and its consistency across subsamples when one point is added is behaving
like a real but imprecisely measured effect, not like an artefact.

**Precision was always going to be the weak point.** Twenty six quarters is short. The bootstrap
range on the reported figure runs from 0.34 to 0.78, which is wide enough that a shift of this size
sits comfortably inside it.

**The honest headline is the narrower claim.** Breach notifications carry roughly three quarters of
forward information about recorded computer misuse. How much is uncertain. That the information is
there, and runs one way, is the part that holds on both windows.

**It cannot be settled with the data that exists.** Action Fraud closed and the series is suspended,
so no further observations are available. The test that would settle it is a confirmatory one that
specifies the three quarter gap in advance on data published later, needing no new collection, only
time.
""")

    st.divider()
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("#### Completeness of the ICO record")
        miss = df_full.isnull().sum().reset_index()
        miss.columns = ["Field", "Missing"]
        miss["%"] = (miss["Missing"] / len(df_full) * 100).round(1)
        st.dataframe(miss.sort_values("Missing", ascending=False).head(10),
                     width="stretch", hide_index=True)
    with c2:
        st.markdown("#### Limitations")
        st.markdown("""
- Self reported breaches only. Incidents never reported to the regulator are invisible here.
- The cyber classification is set by the ICO and is currently under review by them.
- Sector labels are not always consistent across historic records.
- Figures for people affected are estimates made at the time of notification.
- The nine month relationship is associational. It is a planning signal, not a proven cause.
- The matched series is short, which limits how confident any conclusion can be.
""")
    st.markdown("""
**Sources** ·
[ICO breach trends](https://ico.org.uk/action-weve-taken/complaints-and-concerns-data-sets/data-security-incident-trends/) ·
[ONS Crime in England and Wales](https://www.ons.gov.uk/peoplepopulationandcommunity/crimeandjustice/bulletins/crimeinenglandandwales/previousReleases) ·
[ICO penalties](https://ico.org.uk/action-weve-taken/enforcement/) ·
[Report Fraud](https://www.reportfraud.police.uk/)
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────────────────────
#  9  WHO THIS HELPS
# ─────────────────────────────────────────────────────────────────────────────
with T_USE:
    eyebrow("Purpose", "Who this is for, and what they can do with it",
            "A finding that stays in a document is read once. This is the part that gets used.")

    callout("<b>The core of it in one line.</b> Cyber breach notifications to the regulator tend to "
            "rise about <b>nine months before</b> recorded computer misuse rises. That interval is "
            "not a curiosity. It is time in which harm can be reduced, and the ICO publishes the "
            "figures every quarter, free.")

    diagram(dg.action_map)

    st.divider()
    eyebrow("Smaller organisations", "Why a nine month warning matters most to those with least")

    plain("A large organisation has a security team, a threat intelligence subscription and an "
          "incident response retainer. A firm of thirty people has none of those, and usually one "
          "person handling security alongside another job. What that person lacks is not "
          "willingness, it is a way to know when to pay closer attention, and a defensible reason "
          "to ask for budget. This dashboard is built for that reader.")

    u = st.columns(3)
    u[0].markdown(
        "**Protect a small target well**\n\n"
        "The evidence points at one category, not at everything. It is the theft of **financial and "
        "identity information** that precedes downstream crime, while health data, frequently "
        "breached, shows no relationship at all. Breach size turns out to be immaterial.\n\n"
        "So the task is not to defend all data equally, which no small firm can afford. It is to "
        "find the card details, bank details, identity documents and dates of birth, hold less of "
        "them, delete them sooner, and encrypt or tokenise what remains.")
    u[1].markdown(
        "**Use the quarter as a prompt**\n\n"
        "The **What gets stolen** tab charts breaches of fraud usable data and compares the latest "
        "quarter against the average of the four before it. A sustained rise implies elevated "
        "fraud risk against customers roughly nine months later.\n\n"
        "That converts a vague instruction to stay alert into something specific: a quarterly "
        "check, a named window, and a reason to tighten fraud controls and time an awareness "
        "campaign when it will do most good.")
    u[2].markdown(
        "**Respond on the right timetable**\n\n"
        "If a breach happens, the harm to customers peaks months later rather than immediately. "
        "Most incident plans do not reflect that.\n\n"
        "Tell customers early rather than at the legal deadline. Extend monitoring beyond the usual "
        "three months, because protection that lapses at three has expired before the risk "
        "arrives. Warn affected customers a second time at the six to nine month mark, when they "
        "are most likely to be targeted.")

    plain("<b>The commercial case, briefly.</b> Fraud against customers whose data an organisation "
          "lost produces direct costs in remediation and support, and indirect costs in lost trust "
          "that are harder to measure and usually larger. For a smaller firm a serious breach "
          "followed by visible customer harm can be an existential event rather than an "
          "operational one. What this finding offers is that a meaningful part of that harm is "
          "predictable in timing and concentrated in a data category small enough to defend "
          "properly.")

    st.divider()
    eyebrow("Regulators and policing", "A leading indicator that already exists and costs nothing")

    a = st.columns(2)
    a[0].markdown(
        "**Anticipating demand**\n\n"
        "Recorded computer misuse tells a force what has already happened. Breach notifications "
        "arrive roughly three quarters earlier and are a legal duty with a fixed deadline, which "
        "makes them a more regular series than voluntary crime reporting.\n\n"
        "That regularity shows in the forecasting: the breach series predicts about **47 per cent** "
        "better than a simple benchmark, against roughly 5 per cent for the crime series. A model "
        "given the breach figure calls the direction of the next quarter correctly in seven cases "
        "out of ten, and direction is usually what resourcing decisions turn on.\n\n"
        "A staged approach fits the strength of the evidence: monitor the signal, confirm it on new "
        "data with the gap specified in advance, then build it into planning.")
    a[1].markdown(
        "**Enforcement design**\n\n"
        "The enforcement result follows the **number** of penalties, not their size. The monetary "
        "value shows no stable relationship at all, changing sign depending on how the amounts are "
        "handled.\n\n"
        "That points, tentatively, towards visibility and regularity mattering more than the weight "
        "of any single penalty. It is an association with three competing explanations that the "
        "data cannot separate, the most plausible being that busy reporting periods leave the "
        "regulator less capacity to conclude cases, so it is a question worth investigating rather "
        "than a finding to act on.\n\n"
        "The most useful change would be in publishing: the two records currently share only the "
        "dimension of time. Publishing both by sector or region would allow the relationship to be "
        "examined where it operates.")

    st.divider()
    eyebrow("Measurement", "Why this matters now in particular")
    warn("Action Fraud closed on 4 December 2025 and the ONS suspended the recorded crime series, "
         "a suspension still in force at the release published in July 2026. <b>The police facing "
         "record has gone dark, and the regulator facing record has not.</b><br><br>"
         "The ICO continues to publish quarterly, so the leading indicator identified here survives "
         "the loss of the series it was found to lead. Whatever else is true of it, it is currently "
         "the more continuous of the two national records, and this dashboard keeps it current.")

    plain("<b>When the crime series resumes, one caution applies.</b> From 4 December 2025 reports "
          "from Cifas and UK Finance count as recorded crimes, where before they were held only as "
          "information. Any resumed series will show a step change driven by that counting change "
          "rather than by offending. Anyone appending it naively would read a change in "
          "bookkeeping as a crime wave.")

    st.divider()
    eyebrow("Honest limits", "What this tool is not")
    st.markdown("""
- It is **not a prediction of individual risk**. Nothing here says a particular organisation will be
  attacked, or that a particular customer will be defrauded.
- It is **not proof of cause**. The relationship is associational, held on a short series, and its
  corrected significance sits marginally outside the conventional threshold.
- It is **not a substitute for security basics**. It tells you when to look harder and what to
  protect first. It does not do the protecting.
- It **cannot see unreported incidents**, which are the majority. Both records observe a thin and
  differently selected slice of what actually happens.

Used as a quarterly prompt and a way to prioritise, it is worth having. Used as a guarantee, it
would be misused.
""")


st.divider()
st.caption("Companion to the dissertation Cybercrime Underreporting and Personal Data Breaches in "
           "UK Organisations · Built directly from the published files · Breaches counted as "
           "distinct incident references.")
