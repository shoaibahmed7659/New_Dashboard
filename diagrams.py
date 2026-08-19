"""
diagrams.py
===========
Inline SVG diagrams for the dashboard.

Written as SVG strings rather than image files so they scale to any screen
width without blurring, add nothing to the repository size, and can be edited
in place. Every one uses the same palette as the rest of the app.

Each function returns a string. Render with:
    st.markdown(two_records(), unsafe_allow_html=True)
"""

INK = "#111827"
MUTED = "#6b7280"
ACCENT = "#1f5f8b"
CYBER = "#c2410c"
LEAD = "#0f766e"
AMBER = "#b45309"
SLATE = "#64748b"
LINE = "#cbd5e1"

_WRAP = ('<div style="width:100%;max-width:900px;margin:6px auto 14px;">{}</div>')


def _svg(body, vb_w, vb_h):
    return _WRAP.format(
        f'<svg viewBox="0 0 {vb_w} {vb_h}" width="100%" '
        f'xmlns="http://www.w3.org/2000/svg" style="display:block;height:auto;">'
        f'<defs>'
        f'<marker id="ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" '
        f'markerHeight="6" orient="auto-start-reverse">'
        f'<path d="M1 1 L9 5 L1 9 z" fill="context-stroke"/></marker>'
        f'</defs>{body}</svg>')


def _box(x, y, w, h, fill, stroke, r=10):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="1.6"/>')


def _t(x, y, s, size=13, colour=INK, weight="400", anchor="middle"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{colour}" '
            f'font-weight="{weight}" text-anchor="{anchor}" '
            f'font-family="ui-sans-serif,system-ui,sans-serif">{s}</text>')


def _arrow(x1, y1, x2, y2, colour=INK, w=2, dash=""):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{colour}" '
            f'stroke-width="{w}"{d} marker-end="url(#ar)"/>')


# ══════════════════════════════════════════════════════════════════════════════
#  1. THE TWO RECORDS  (Overview tab)
# ══════════════════════════════════════════════════════════════════════════════
def two_records():
    b = []
    b.append(_t(430, 26, "Two national records, kept for different reasons", 16, INK, "600"))

    # left column, organisations to ICO. Narrower than the canvas so the middle
    # stays clear for the arrow and its label.
    b.append(_box(20, 50, 320, 74, "#eef4f9", ACCENT))
    b.append(_t(180, 78, "ORGANISATIONS", 13, ACCENT, "700"))
    b.append(_t(180, 100, "a company loses customer data", 12, INK))
    b.append(_arrow(180, 130, 180, 158, ACCENT))
    b.append(_t(180, 148, "must report in 72 hours", 11, ACCENT, "600", "start"))
    b.append(_box(20, 164, 320, 82, "#eef4f9", ACCENT))
    b.append(_t(180, 192, "ICO", 15, ACCENT, "700"))
    b.append(_t(180, 214, "breach notifications", 12, INK))
    b.append(_t(180, 232, "a legal duty, so the record is regular", 10.5, MUTED))

    # right column, individuals to Action Fraud
    b.append(_box(520, 50, 320, 74, "#fdf2ec", CYBER))
    b.append(_t(680, 78, "INDIVIDUALS", 13, CYBER, "700"))
    b.append(_t(680, 100, "a person is defrauded", 12, INK))
    b.append(_arrow(680, 130, 680, 158, CYBER))
    b.append(_t(690, 148, "may or may not report", 11, CYBER, "600", "start"))
    b.append(_box(520, 164, 320, 82, "#fdf2ec", CYBER))
    b.append(_t(680, 192, "ACTION FRAUD", 15, CYBER, "700"))
    b.append(_t(680, 214, "recorded computer misuse", 12, INK))
    b.append(_t(680, 232, "voluntary, so most never appears", 10.5, MUTED))

    # the join. Label sits ABOVE the arrow in the clear 180px gap between boxes.
    b.append(_t(430, 190, "about nine", 11.5, LEAD, "700"))
    b.append(_t(430, 204, "months later", 11.5, LEAD, "700"))
    b.append(_arrow(344, 222, 516, 222, LEAD, 2.6))

    b.append(_box(150, 274, 560, 62, "#effcf8", LEAD))
    b.append(_t(430, 300, "THE FINDING", 12, LEAD, "700"))
    b.append(_t(430, 322, "breaches on the left tend to rise before crime on the right",
                12.5, INK))
    b.append(_t(430, 360, "Their totals are never compared. One notification may cover "
                          "millions of people; one offence is one victim.", 11, MUTED))
    return _svg("".join(b), 860, 378)


# ══════════════════════════════════════════════════════════════════════════════
#  2. THE NINE MONTH WINDOW  (Early warning tab)
# ══════════════════════════════════════════════════════════════════════════════
def nine_month_timeline():
    b = []
    b.append(_t(430, 24, "What the nine months are for", 16, INK, "600"))

    y = 96
    b.append(f'<line x1="60" y1="{y}" x2="800" y2="{y}" stroke="{LINE}" stroke-width="3"/>')

    # three moments
    for cx, lab, sub, col in [(110, "Breach", "data is taken", CYBER),
                              (200, "Reported", "ICO is told", ACCENT),
                              (760, "Fraud peaks", "victims report", CYBER)]:
        b.append(f'<circle cx="{cx}" cy="{y}" r="9" fill="{col}"/>')
        b.append(_t(cx, y - 22, lab, 12.5, col, "700"))
        b.append(_t(cx, y + 30, sub, 11, MUTED))

    # the usable window
    b.append(f'<rect x="200" y="{y - 6}" width="560" height="12" fill="{LEAD}" opacity="0.22"/>')
    b.append(_t(480, y - 24, "roughly nine months", 13, LEAD, "700"))

    # actions inside the window
    acts = [
        (250, "Tell customers", "early, not at the deadline"),
        (430, "Extend monitoring", "past the usual three months"),
        (620, "Warn again", "at six to nine months"),
    ]
    for cx, head, sub in acts:
        b.append(_arrow(cx, y + 46, cx, y + 66, LEAD, 1.6))
        b.append(_box(cx - 92, y + 72, 184, 56, "#effcf8", LEAD, 8))
        b.append(_t(cx, y + 94, head, 12.5, LEAD, "700"))
        b.append(_t(cx, y + 112, sub, 11, INK))

    b.append(_t(430, y + 158, "Most incident plans assume the harm is immediate. "
                              "On this evidence it is not.", 11.5, MUTED))
    return _svg("".join(b), 860, 275)


# ══════════════════════════════════════════════════════════════════════════════
#  3. THE PIPELINE  (Data pipeline tab)
# ══════════════════════════════════════════════════════════════════════════════
def pipeline_flow():
    b = []
    b.append(_t(430, 24, "From published files to the numbers on screen", 16, INK, "600"))

    # sources
    srcs = [("50 ONS editions", "rolling annual totals"),
            ("ICO incident record", "206,140 rows"),
            ("ICO penalties", "the fines register")]
    for i, (a, c) in enumerate(srcs):
        yy = 52 + i * 66
        b.append(_box(20, yy, 190, 52, "#f4f6f8", SLATE, 8))
        b.append(_t(115, yy + 22, a, 12, INK, "600"))
        b.append(_t(115, yy + 40, c, 10.5, MUTED))
        b.append(_arrow(212, yy + 26, 250, 26 + 118, SLATE, 1.4))

    # stages
    stages = [("FIND", "by keyword,\nnot by name"),
              ("READ", "right sheet,\nright column"),
              ("RECOVER", "quarters from\nannual totals"),
              ("COUNT", "breaches,\nnot rows")]
    for i, (h, s) in enumerate(stages):
        x = 252 + i * 118
        b.append(_box(x, 118, 104, 66, "#eef4f9", ACCENT, 8))
        b.append(_t(x + 52, 142, h, 12.5, ACCENT, "700"))
        for j, ln in enumerate(s.split("\n")):
            b.append(_t(x + 52, 158 + j * 14, ln, 10, INK))
        if i < 3:
            b.append(_arrow(x + 106, 151, x + 116, 151, ACCENT, 1.6))

    b.append(_arrow(728, 151, 762, 151, ACCENT, 1.8))
    b.append(_box(764, 112, 82, 78, "#effcf8", LEAD, 8))
    b.append(_t(805, 140, "ONE", 12, LEAD, "700"))
    b.append(_t(805, 156, "TABLE", 12, LEAD, "700"))
    b.append(_t(805, 176, "27 quarters", 10, INK))

    # outputs
    b.append(_arrow(805, 192, 805, 218, LEAD, 1.6))
    b.append(_box(600, 224, 246, 44, "#f4f6f8", SLATE, 8))
    b.append(_t(723, 244, "every chart and statistic", 12, INK, "600"))
    b.append(_t(723, 260, "recomputed, never stored", 10.5, MUTED))

    b.append(_t(430, 292, "Checked on every load: four recovered quarters must add back to "
                          "the published total,", 11, MUTED))
    b.append(_t(430, 308, "and Action Fraud must be the longer of the two series.", 11, MUTED))
    return _svg("".join(b), 860, 322)


# ══════════════════════════════════════════════════════════════════════════════
#  4. WHAT TO DO  (Who this helps tab)
# ══════════════════════════════════════════════════════════════════════════════
def action_map():
    b = []
    b.append(_t(430, 24, "What to do with this, depending on who you are", 16, INK, "600"))

    b.append(_box(320, 44, 220, 46, "#effcf8", LEAD, 10))
    b.append(_t(430, 63, "THE SIGNAL", 12, LEAD, "700"))
    b.append(_t(430, 80, "breaches rise, crime follows", 11, INK))

    # two branches
    b.append(_arrow(390, 92, 250, 122, LEAD, 1.8))
    b.append(_arrow(470, 92, 610, 122, LEAD, 1.8))

    # left, business
    b.append(_box(30, 126, 400, 40, "#eef4f9", ACCENT, 8))
    b.append(_t(230, 152, "IF YOU RUN A BUSINESS", 13, ACCENT, "700"))
    biz = [("Hold less fraud usable data", "card, bank, identity, dates of birth"),
           ("Watch the quarterly figure", "a rise means act in nine months"),
           ("Plan for late harm", "monitoring that lasts past three months")]
    for i, (h, s) in enumerate(biz):
        yy = 176 + i * 58
        b.append(_box(30, yy, 400, 48, "#ffffff", LINE, 8))
        b.append(_t(230, yy + 20, h, 12, INK, "600"))
        b.append(_t(230, yy + 37, s, 10.5, MUTED))

    # right, authority
    b.append(_box(430, 126, 400, 40, "#fdf2ec", CYBER, 8))
    b.append(_t(630, 152, "IF YOU ARE A REGULATOR OR FORCE", 13, CYBER, "700"))
    auth = [("Use breaches to anticipate demand", "they forecast better than crime does"),
            ("Act often rather than severely", "the pattern follows count, not size"),
            ("Publish by sector and region", "the records share only time today")]
    for i, (h, s) in enumerate(auth):
        yy = 176 + i * 58
        b.append(_box(430, yy, 400, 48, "#ffffff", LINE, 8))
        b.append(_t(630, yy + 20, h, 12, INK, "600"))
        b.append(_t(630, yy + 37, s, 10.5, MUTED))

    b.append(_box(150, 356, 560, 40, "#fffaf0", AMBER, 8))
    b.append(_t(430, 381, "A planning signal, not a guarantee. It says when to look harder "
                          "and what to protect first.", 11.5, "#78350f"))
    return _svg("".join(b), 860, 408)


# ══════════════════════════════════════════════════════════════════════════════
#  5. WHY TRENDS MISLEAD  (Method tab)
# ══════════════════════════════════════════════════════════════════════════════
def trend_trap():
    b = []
    b.append(_t(430, 24, "Why the trend has to be removed before anything is measured",
                15.5, INK, "600"))

    # left panel, two rising lines
    b.append(_box(30, 46, 380, 170, "#ffffff", LINE, 8))
    b.append(_t(220, 68, "Two unrelated series that both rise", 12.5, INK, "600"))
    pts1 = "50,190 110,178 170,170 230,150 290,140 350,120 390,110"
    pts2 = "50,196 110,190 170,172 230,166 290,146 350,136 390,124"
    b.append(f'<polyline points="{pts1}" fill="none" stroke="{ACCENT}" stroke-width="2.4"/>')
    b.append(f'<polyline points="{pts2}" fill="none" stroke="{CYBER}" stroke-width="2.4"/>')
    b.append(_t(220, 208, "they correlate at about 0.76, on average", 11, MUTED))

    # right panel, trend removed
    b.append(_box(450, 46, 380, 170, "#ffffff", LINE, 8))
    b.append(_t(640, 68, "The same pair, trend removed", 12.5, INK, "600"))
    b.append(f'<line x1="470" y1="152" x2="810" y2="152" stroke="{LINE}" stroke-width="1.4"/>')
    pts3 = "470,150 510,160 550,142 590,158 630,146 670,156 710,144 750,158 790,148"
    pts4 = "470,156 510,144 550,158 590,146 630,158 670,142 710,158 750,146 790,156"
    b.append(f'<polyline points="{pts3}" fill="none" stroke="{ACCENT}" stroke-width="2.4"/>')
    b.append(f'<polyline points="{pts4}" fill="none" stroke="{CYBER}" stroke-width="2.4"/>')
    b.append(_t(640, 208, "nothing left, which is the honest answer", 11, MUTED))

    b.append(_box(150, 234, 560, 46, "#fffaf0", AMBER, 8))
    b.append(_t(430, 254, "Almost every real world count rises over time.", 12, "#78350f", "600"))
    b.append(_t(430, 271, "A high correlation between two rising lines proves nothing on its own.",
                11.5, "#78350f"))
    return _svg("".join(b), 860, 292)
