"""Merge Part 1 and Part 3 decks, correct Part 1 slide 3, add Part 2 (data pipeline) slides.

Usage: venv/bin/python build_deck.py <fundamentals.pptx> <forecasting.pptx> <out.pptx>
"""
import copy
import re
import sys

from lxml import etree
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

FUND, FORE, OUT = sys.argv[1:4]
REPO = "https://github.com/asharaff967/aave_token_value"
REPO_COMMIT = "0fe1d30264030e057b3401ab722cc7dcd674ef37"

# Palette and type, taken from the existing decks
NAVY, INK, MUTED, RULE = "182342", "182342", "657084", "E2E5EF"
PURPLE, PURPLE_D, BLUE, GREEN, GOLD = "6447D3", "4830A3", "397DCC", "168B70", "9A6A1C"
LAV, LBLUE, LGREEN, LGOLD = "ECE8FA", "E6EFFA", "E7F8F3", "FBF3E4"
LIGHT_BG, DARK_BG, WHITE = "F8F8FB", "11182C", "FFFFFF"
FONT = "Aptos"

prs = Presentation(FUND)
src = Presentation(FORE)
BLANK = prs.slide_layouts[0]
NS = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main",
      "p": "http://schemas.openxmlformats.org/presentationml/2006/main"}


# ------------------------------------------------------------------ helpers

def rgb(h):
    return RGBColor.from_string(h)


def set_bg(slide, color):
    f = slide.background.fill
    f.solid()
    f.fore_color.rgb = rgb(color)


def text(slide, x, y, w, h, runs, size=14, color=INK, bold=False, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, name=None, spacing=None):
    """runs: str, or list of paragraphs; each paragraph a str or list of (text, overrides) tuples."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    paras = runs if isinstance(runs, list) else [runs]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        if spacing:
            p.space_after = Pt(spacing)
        for t, o in ([(para, {})] if isinstance(para, str) else para):
            r = p.add_run()
            r.text = t
            f = r.font
            f.name = FONT
            f.size = Pt(o.get("size", size))
            f.bold = o.get("bold", bold)
            f.color.rgb = rgb(o.get("color", color))
    return tb


def box(slide, x, y, w, h, fill, line=None, radius=0.06, name=None):
    s = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    s.adjustments[0] = radius
    s.fill.solid()
    s.fill.fore_color.rgb = rgb(fill)
    if line:
        s.line.color.rgb = rgb(line)
        s.line.width = Pt(0.7)
    else:
        s.line.fill.background()
    s.shadow.inherit = False
    if name:
        s.name = name
    return s


def circle(slide, x, y, d, fill, label, size=12):
    s = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(d), Inches(d))
    s.fill.solid()
    s.fill.fore_color.rgb = rgb(fill)
    s.line.fill.background()
    s.shadow.inherit = False
    tf = s.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = label
    r.font.name, r.font.size, r.font.bold, r.font.color.rgb = FONT, Pt(size), True, rgb(WHITE)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    return s


def hline(slide, x, y, w, color=RULE, weight=1.0):
    ln = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x), Inches(y), Inches(x + w), Inches(y))
    ln.line.color.rgb = rgb(color)
    ln.line.width = Pt(weight)
    return ln


def header(slide, kicker, title, subtitle):
    text(slide, 0.60, 0.30, 11.0, 0.27, kicker, size=10.5, color=PURPLE, bold=True, name="Kicker")
    text(slide, 0.60, 0.73, 12.12, 0.64, title, size=28, color=INK, bold=True, name="Title")
    text(slide, 0.62, 1.36, 12.0, 0.30, subtitle, size=13, color=MUTED, name="Subtitle")
    hline(slide, 0.60, 1.75, 12.13)


def footer(slide, source):
    hline(slide, 0.62, 7.10, 12.08, weight=0.8)
    text(slide, 0.62, 7.18, 5.0, 0.15, "ADVANCED BLOCKCHAIN  /  GROUP 1", size=8.2, color=MUTED, bold=True, name="Footer")
    text(slide, 4.72, 7.16, 7.0, 0.20, [[("SOURCE  ", {"bold": True}), (source, {})]], size=7.8, color=MUTED,
         align=PP_ALIGN.RIGHT, name="Source")
    text(slide, 12.20, 7.15, 0.48, 0.22, "00", size=9.1, color=PURPLE, bold=True, align=PP_ALIGN.RIGHT, name="Page number")


def notes(slide, body):
    slide.notes_slide.notes_text_frame.text = body


def style_chart(chart, number_format, colors, label_size=12, axis_size=12):
    chart.has_legend = False
    chart.has_title = False
    chart.font.name = FONT
    chart.font.size = Pt(axis_size)
    chart.font.color.rgb = rgb(MUTED)
    plot = chart.plots[0]
    plot.gap_width = 45
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.number_format = number_format
    dl.number_format_is_linked = False
    dl.position = XL_LABEL_POSITION.OUTSIDE_END
    dl.font.size = Pt(label_size)
    dl.font.bold = True
    dl.font.color.rgb = rgb(INK)
    va = chart.value_axis
    va.visible = False
    va.has_major_gridlines = False
    ca = chart.category_axis
    ca.format.line.color.rgb = rgb(RULE)
    ca.tick_labels.font.size = Pt(axis_size)
    ca.tick_labels.font.color.rgb = rgb(INK)
    ser = plot.series[0]
    for i, c in enumerate(colors):
        pt = ser.points[i]
        pt.format.fill.solid()
        pt.format.fill.fore_color.rgb = rgb(c)


def find(slide, needle):
    for sh in slide.shapes:
        if sh.has_text_frame and needle in sh.text_frame.text:
            return sh
    raise KeyError(needle)


def replace_text(shape, new, keep_paragraph=0):
    """Replace a shape's text, keeping the first run's formatting."""
    tf = shape.text_frame
    paras = list(tf.paragraphs)
    p = paras[keep_paragraph]
    runs = list(p.runs)
    runs[0].text = new
    for r in runs[1:]:
        r._r.getparent().remove(r._r)
    for i, other in enumerate(paras):
        if i != keep_paragraph:
            other._p.getparent().remove(other._p)


def clone_slide(src_slide, bg):
    """Copy a slide's shapes (not placeholders) and notes into a new slide in prs."""
    new = prs.slides.add_slide(BLANK)
    set_bg(new, bg)
    tree = new.shapes._spTree
    for el in src_slide.shapes._spTree:
        tag = etree.QName(el).localname
        if tag in ("nvGrpSpPr", "grpSpPr"):
            continue
        if el.find(".//p:nvPr/p:ph", NS) is not None:
            continue
        tree.append(copy.deepcopy(el))
    if src_slide.has_notes_slide:
        notes(new, src_slide.notes_slide.notes_text_frame.text)
    return new


def source_of(src_slide):
    for sh in src_slide.shapes:
        if sh.is_placeholder and sh.has_text_frame and sh.text_frame.text.startswith("SOURCE"):
            return sh.text_frame.text.replace("SOURCE", "", 1).strip()
    return ""


# ------------------------------------------------------------------ Part 1 corrections

fund = list(prs.slides)
s3 = fund[2]
rev_chart = [sh for sh in s3.shapes if sh.has_chart and sh.left > Inches(6)][0].chart
cd = CategoryChartData(number_format='"$"0.00"M"')
cd.categories = ["USDT", "WETH", "USDC"]
cd.add_series("Estimated 30-day protocol revenue", (0.993459, 0.969243, 0.977821))
rev_chart.replace_data(cd)
replace_text(find(s3, "Ethereum v3 Core markets"),
             "Ethereum v3 Core markets, 17 Oct to 15 Nov 2026. WETH carries 68% more debt than USDC but earns the same.")
replace_text(find(s3, "Average borrow APR"),
             "Average borrow APR     USDC 5.06%     WETH 2.00%     USDT 4.96%")
replace_text(find(s3, "Uses midnight rates"),
             "Uses each day's average borrow rate and the reserve factor in force that day. Covers lending interest in these three reserves.")
replace_text(find(s3, "SOURCE"), "SOURCE  Phase 3 pool panel (corrected estimate methodology)")
notes(s3, """Speaker script, approximately 50 seconds

This comparison answers the first question using three actual Ethereum reserves. WETH had the largest average loan balance, almost four billion dollars, about sixty-eight percent more than USDC. Yet all three reserves earned almost the same estimated lending revenue, just under one million dollars each over thirty days. The reason is the rate: WETH borrowers paid about two percent, against roughly five percent for the two stablecoins. Our estimate combines each day's debt, that day's average borrow rate and the reserve factor in force. The example shows why we examine loans together with rates and utilization. The regressions will test their information content for token returns.

Research notes and sources
Phase 3 pool_panel, Ethereum v3 Core reserves, 17 Oct to 15 Nov 2026 inclusive, 30 observations per reserve. Estimate = sum(debt x daily average borrow APR x reserve factor / 365). Average APR is the mean of daily averages. Excludes flash-loan, liquidation, GHO and partner fees and does not deduct costs.
Correction: an earlier version used the rate read at midnight, which overstated USDC (8.85% average APR, $1.68M). Daily averages from the on-chain interest index give 5.06% and $0.98M.

Data pipeline
""" + f"{REPO}/tree/{REPO_COMMIT}")

# Point every pipeline link at the final commit
for s in fund:
    if s.has_notes_slide:
        tf = s.notes_slide.notes_text_frame
        for p in tf.paragraphs:
            for r in p.runs:
                if "tree/5375248e" in r.text:
                    r.text = re.sub(r"tree/[0-9a-f]{40}", f"tree/{REPO_COMMIT}", r.text)

# ------------------------------------------------------------------ title slide: names

TITLE = fund[0]
text(TITLE, 0.78, 5.80, 9.4, 0.40, "Abhinav, Candice and Yiting", size=18, color="C8BDFC", bold=True, name="Presenters")
fore = list(src.slides)

# ------------------------------------------------------------------ agenda

ag = prs.slides.add_slide(BLANK)
set_bg(ag, LIGHT_BG)
header(ag, "AGENDA", "Can Aave's lending data predict AAVE returns?",
       "We look at how the business works, build the data to measure it, then test it.")
parts = [
    ("1", PURPLE, LAV, "Fundamentals", "How borrowing makes money for Aave, where that money comes from, and how it can reach token holders.", "Slides 3–8"),
    ("2", GREEN, LGREEN, "Data pipeline", "How we built a daily dataset of every Aave pool, and what it told us about the model.", "Slides 9–12"),
    ("3", BLUE, LBLUE, "Forecasting", "Whether lending data help predict next week's AAVE return better than the market alone.", "Slides 13–15"),
]
for i, (n, c, tint, name, desc, rng) in enumerate(parts):
    x = 0.60 + i * 4.13
    box(ag, x, 2.10, 3.90, 3.85, WHITE, line=RULE, name=f"Part {n} card")
    circle(ag, x + 0.30, 2.40, 0.62, c, n, size=20)
    text(ag, x + 0.30, 3.25, 3.30, 0.45, name, size=22, bold=True)
    text(ag, x + 0.30, 3.80, 3.30, 1.40, desc, size=14, color=MUTED)
    box(ag, x + 0.30, 5.30, 1.60, 0.40, tint, radius=0.3)
    text(ag, x + 0.30, 5.30, 1.60, 0.40, rng, size=12, bold=True, color=c, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
text(ag, 0.62, 6.30, 12.0, 0.50,
     [[("The idea we test throughout:  ", {"bold": True, "color": PURPLE_D}),
       ("loans outstanding tell us more about AAVE than TVL does, once BTC and ETH are accounted for.", {})]],
     size=14)
footer(ag, "Research outline and team presentations")
notes(ag, "About 20 seconds. Our question is simple: does what happens in Aave's lending business help explain or predict the AAVE token's returns? First we'll walk through how the business works. Then I'll show the data we built to measure it. Then we'll go through how we're testing it. The idea running through all three: loans outstanding should matter more than TVL, once you account for the overall crypto market.")

# ------------------------------------------------------------------ Part 2 slide A: the pipeline

a = prs.slides.add_slide(BLANK)
set_bg(a, LIGHT_BG)
header(a, "DATA PIPELINE", "How we built the dataset",
       "All free public sources. Everything rebuilds from saved raw data with one command.")
cols = [
    ("SOURCES", PURPLE, ["DefiLlama: TVL, loans, fees, revenue", "The Graph: 18 Aave subgraphs", "Aave v3 and v4 APIs", "Coinbase: daily prices"]),
    ("RAW CACHE", BLUE, ["Every download saved with a timestamp", "Only re-downloaded when we ask", "Nothing is edited by hand"]),
    ("TRANSFORM", GREEN, ["One snapshot per day at midnight UTC", "Every pool read at that moment", "Gaps are logged, never filled in"]),
    ("OUTPUTS", GOLD, ["One row per pool per day", "Chain totals next to DefiLlama's", "Daily AAVE, BTC and ETH prices"]),
]
for i, (h, c, items) in enumerate(cols):
    x = 0.60 + i * 3.10
    box(a, x, 2.05, 2.80, 2.55, WHITE, line=RULE)
    text(a, x + 0.22, 2.22, 2.40, 0.26, h, size=11, bold=True, color=c)
    text(a, x + 0.22, 2.62, 2.40, 1.90, items, size=12.5, color=INK, spacing=6)
    if i < 3:
        text(a, x + 2.80, 3.10, 0.30, 0.40, "›", size=26, bold=True, color=MUTED, align=PP_ALIGN.CENTER)
stats = [("454", "pools"), ("21", "chains"), ("3", "versions (v2, v3, v4)"), ("6 yrs", "of daily data"), ("412k", "rows")]
for i, (big, lab) in enumerate(stats):
    x = 0.60 + i * 2.48
    text(a, x, 4.85, 2.30, 0.62, big, size=36, bold=True, color=PURPLE_D)
    text(a, x, 5.48, 2.30, 0.30, lab, size=12, color=MUTED)
box(a, 0.60, 6.00, 12.12, 0.82, LGREEN, radius=0.12)
text(a, 0.85, 6.08, 11.7, 0.66,
     [[("Does it match?  ", {"bold": True, "color": GREEN}),
       ("Our v3 totals are within 1% of DefiLlama's, and the numbers on slide 3 come out exactly the same.", {})]],
     size=13, anchor=MSO_ANCHOR.MIDDLE)
footer(a, f"Project repository {REPO.replace('https://', '')}; reports/coverage.md, panel_vs_defillama.csv")
notes(a, "Speaker script, approximately 50 seconds\n\nMy part was the data. Every number in this presentation comes out of one pipeline. It pulls from four free sources: DefiLlama for protocol totals, fees and revenue; Aave's subgraphs for the history of each lending pool; Aave's own APIs for the newest chains and V4; and Coinbase for prices. Every download is saved with a timestamp, so anyone on the team can rebuild the whole thing with one command.\n\nWe take one snapshot per day at midnight UTC, and read every pool at that moment. That gives us 454 pools across 21 chains, daily back to December 2020.\n\nTo check it, we compared our totals against DefiLlama. Version 3 is within one percent, and the snapshot numbers on slide 3 match exactly.\n\nResearch notes\nPool panel: data/processed/pool_panel.parquet. Subgraph markets: Ethereum (Core, Prime, EtherFi), Polygon, Avalanche, Arbitrum, OP Mainnet, Gnosis, BSC, Base, Scroll, ZKsync, Linea, Sonic, Monad, plus v2 on Ethereum, Polygon, Avalanche. Aave API markets: Plasma, Mantle, Celo, MegaETH, Soneium, X Layer, Ink, Horizon. V4 from the Aave v4 API.\n" + f"{REPO}/tree/{REPO_COMMIT}")

# ------------------------------------------------------------------ Part 2 slide B: revenue ranking

b = prs.slides.add_slide(BLANK)
set_bg(b, LIGHT_BG)
header(b, "WHERE REVENUE COMES FROM", "Most of the revenue comes from three pools",
       "Our estimate for each pool over the last 12 months. Public dashboards only break this down by chain.")
box(b, 0.60, 2.00, 7.55, 4.75, WHITE, line=RULE)
text(b, 0.85, 2.15, 7.0, 0.32, "Top 10 pools, estimated revenue, last 12 months", size=16, bold=True)
top = [("WETH · Ethereum · v3", 17.18), ("USDT · Ethereum · v3", 12.87), ("USDC · Ethereum · v3", 11.50),
       ("USDe · Ethereum · v3", 3.14), ("USDT0 · Plasma · v3", 2.20), ("USDe · Plasma · v3", 1.57),
       ("DAI · Ethereum · v3", 1.41), ("USDC · Base · v3", 0.96), ("WETH · Arbitrum · v3", 0.90),
       ("RLUSD · Ethereum · v3", 0.88)]
cd = CategoryChartData(number_format='"$"0.00"M"')
cd.categories = [t[0] for t in reversed(top)]
cd.add_series("Estimated revenue", [t[1] for t in reversed(top)])
gf = b.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(0.80), Inches(2.55), Inches(7.20), Inches(4.05), cd)
gf.name = "Top 10 pools chart"
style_chart(gf.chart, '"$"0.0"M"', [MUTED] * 7 + [PURPLE] * 3, label_size=11, axis_size=11)
cards = [
    ("BY CHAIN", PURPLE, LAV, [("Ethereum", "81.0%"), ("Plasma", "6.4%"), ("Arbitrum", "3.1%"), ("Base", "2.7%")]),
    ("BY ASSET TYPE", GREEN, LGREEN, [("Stablecoins", "66.7%"), ("ETH", "31.8%"), ("BTC", "0.7%"), ("Other", "0.9%")]),
]
for i, (h, c, tint, rows) in enumerate(cards):
    y = 2.00 + i * 2.42
    box(b, 8.40, y, 4.32, 2.25, tint)
    text(b, 8.65, y + 0.15, 3.8, 0.26, h, size=11, bold=True, color=c)
    for j, (k, v) in enumerate(rows):
        text(b, 8.65, y + 0.55 + j * 0.40, 2.6, 0.34, k, size=14)
        text(b, 10.90, y + 0.55 + j * 0.40, 1.55, 0.34, v, size=14, bold=True, color=c, align=PP_ALIGN.RIGHT)
text(b, 0.62, 6.82, 12.0, 0.24,
     "How we estimate it: daily loans × that day's borrow rate × Aave's cut (reserve factor). Lending interest only, so it totals $62M vs. about $87M on DefiLlama.",
     size=10.5, color=MUTED)
footer(b, "Phase 3 pool panel; data/processed/pool_revenue_ranking.csv")
notes(b, "Speaker script, approximately 45 seconds\n\nOur professor wanted to know which pools and chains actually make the money. Public dashboards stop at the chain level, so we estimated it for every pool: each day's loans, times that day's borrow rate, times Aave's cut.\n\nThree Ethereum pools, WETH, USDT and USDC, bring in about two-thirds of it. Plasma is second by chain, mostly from one stablecoin pool, which is interesting since it only launched in September 2025. And BTC is under one percent even though billions of dollars of it sit in Aave. People post BTC as collateral; they don't borrow it.\n\nThis only counts lending interest, which is why it comes to sixty-two million against about eighty-seven on DefiLlama.\n\nResearch notes\nWindow 17 Nov 2025 to 16 Nov 2026. Markets on the same chain and version are summed. Full ranking of 252 pools with revenue in data/processed/pool_revenue_ranking.csv. DefiLlama comparison: 15 Nov 2025 to 14 Nov 2026, slide 5.\n" + f"{REPO}/tree/{REPO_COMMIT}")

# ------------------------------------------------------------------ Part 2 slide C: collinearity

c = prs.slides.add_slide(BLANK)
set_bg(c, LIGHT_BG)
header(c, "FEATURE DESIGN", "In dollars, loans and TVL mostly just follow ETH",
       "Weekly changes, Feb 2023 to Nov 2026. Counting tokens instead of dollars strips most of that out.")
box(c, 0.60, 2.00, 6.70, 4.30, WHITE, line=RULE)
text(c, 0.85, 2.15, 6.2, 0.32, "How much of each weekly move ETH explains", size=16, bold=True)
cd = CategoryChartData(number_format="0%")
cd.categories = ["Loans (token quantities)", "AAVE price", "Loans (USD)", "TVL (USD)", "Supplied (USD)"]
cd.add_series("R² on ETH return", (0.09, 0.55, 0.65, 0.65, 0.69))
gf = c.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(0.80), Inches(2.60), Inches(6.30), Inches(3.55), cd)
gf.name = "ETH exposure chart"
style_chart(gf.chart, "0%", [GREEN, MUTED, PURPLE, PURPLE, PURPLE], label_size=12, axis_size=12)
facts = [
    ("0.87", "how closely weekly TVL growth and loan growth move together, in dollars", PURPLE, LAV),
    ("933 → 1.1", "overlap score (VIF) for TVL with every size measure in one model, vs. with just ETH, loans in tokens and revenue", BLUE, LBLUE),
]
for i, (big, lab, col, tint) in enumerate(facts):
    y = 2.00 + i * 2.20
    box(c, 7.55, y, 5.17, 2.00, tint)
    text(c, 7.80, y + 0.20, 4.7, 0.70, big, size=36, bold=True, color=col)
    text(c, 7.80, y + 0.95, 4.7, 0.90, lab, size=13, color=INK)
text(c, 0.62, 6.50, 12.1, 0.45,
     [[("What this means for Part 3:  ", {"bold": True, "color": PURPLE_D}),
       ("a TVL model vs. a loans model in dollars is really ETH vs. ETH. Measure loans in tokens and keep ETH as a control.", {})]],
     size=13)
footer(c, "Phase 3 pool panel and DefiLlama via the pipeline; weekly values at Sunday 00:00 UTC")
notes(c, "Speaker script, approximately 50 seconds\n\nOur professor warned us that TVL, deposits and loans are all tangled up with each other, so one would swallow the others in a regression. The data back him up. Measured in dollars, about two-thirds of their weekly movement is just ETH's price moving. TVL growth and loan growth move together at 0.87.\n\nThe fix is to count tokens instead of dollars: how many ETH or USDC are actually borrowed. That version is only nine percent explained by ETH, so it tells us whether people are really borrowing more. With ETH, loans in tokens and revenue in the same model, the overlap problem goes away.\n\nThat's why Part 3 uses price-adjusted numbers and keeps ETH as a control.\n\nResearch notes\nWeekly stocks at Sunday 00:00 UTC, flows summed over the prior seven days, log changes, 12 Feb 2023 to 15 Nov 2026. Loans in tokens: each pool's borrowed quantity valued at its average price over the sample, summed. R² from a one-variable regression on the ETH log return. Exploratory; the weekly panel will apply stricter observability rules.\n" + f"{REPO}/tree/{REPO_COMMIT}")

# ------------------------------------------------------------------ Part 2 slide D: feature readiness

d = prs.slides.add_slide(BLANK)
set_bg(d, LIGHT_BG)
header(d, "DATA FOR PART 3", "What data we have for the forecast model",
       "Checked against the feature list on slide 13. We cut the five features with no data source.")
rows = [
    ("Market", "AAVE, BTC, ETH returns; momentum; realized volatility", "", ""),
    ("Lending activity", "Loan growth in tokens; utilization; borrow APR; net supplied flows", "", "Active borrowers"),
    ("Revenue", "Revenue and fees; buyback regime", "GHO supply", "Market cap / revenue"),
    ("Leverage", "stETH − WETH borrow spread", "Liquidations", "Perp funding; bad debt; governance votes"),
    ("Macro & regulation", "USDC deposit APY", "T-bill yield (FRED); stablecoin supply; regulatory event dates", ""),
]
heads = [("Family", NAVY), ("Have it", GREEN), ("Source found, not built", BLUE), ("Cut: no source", GOLD)]
widths = [2.55, 4.05, 2.55, 2.97]
tbl = d.shapes.add_table(len(rows) + 1, 4, Inches(0.60), Inches(2.00), Inches(sum(widths)), Inches(3.55)).table
for j, w in enumerate(widths):
    tbl.columns[j].width = Inches(w)
for j, (h, col) in enumerate(heads):
    cell = tbl.cell(0, j)
    cell.fill.solid()
    cell.fill.fore_color.rgb = rgb(NAVY)
    tf = cell.text_frame
    tf.paragraphs[0].text = ""
    r = tf.paragraphs[0].add_run()
    r.text = h
    r.font.name, r.font.size, r.font.bold, r.font.color.rgb = FONT, Pt(13), True, rgb(WHITE)
for i, row in enumerate(rows, start=1):
    for j, val in enumerate(row):
        cell = tbl.cell(i, j)
        cell.fill.solid()
        cell.fill.fore_color.rgb = rgb(WHITE if i % 2 else LIGHT_BG)
        cell.margin_top = cell.margin_bottom = Inches(0.06)
        tf = cell.text_frame
        tf.word_wrap = True
        r = tf.paragraphs[0].add_run()
        r.text = val if val else "—"
        r.font.name, r.font.size = FONT, Pt(12.5)
        r.font.bold = j == 0
        r.font.color.rgb = rgb([INK, GREEN, BLUE, GOLD][j] if val and j else (INK if j == 0 else MUTED))
box(d, 0.60, 5.85, 5.95, 1.05, LAV)
text(d, 0.85, 5.95, 5.5, 0.85,
     [[("Next up:  ", {"bold": True, "color": PURPLE_D}),
       ("the weekly dataset, with weeks ending Sunday midnight UTC and only data known by then.", {})]],
     size=12.5, anchor=MSO_ANCHOR.MIDDLE)
box(d, 6.77, 5.85, 5.95, 1.05, LGOLD)
text(d, 7.02, 5.95, 5.5, 0.85,
     [[("Watch out:  ", {"bold": True, "color": GOLD}),
       ("five smaller chains only have pool rates from Nov 2025, and V4 has six months of data.", {})]],
     size=12.5, anchor=MSO_ANCHOR.MIDDLE)
footer(d, "Pipeline coverage report (reports/coverage.md) against the Part 3 feature list")
notes(d, "Speaker script, approximately 40 seconds\n\nThis bridges into the forecasting part. Most of what the model needs we already have: prices, loan growth in tokens, utilization, rates, revenue and the buyback periods. GHO supply, liquidations, the T-bill yield, stablecoin supply and the regulatory event dates have sources but aren't built in yet. We cut the five features we couldn't find data for, like perp funding and bad debt. For looped borrowing we use the stETH versus WETH borrow spread instead, which we've already built.\n\nNext I'm building the weekly dataset, with weeks ending Sunday at midnight UTC so nothing from the future leaks in. Two caveats: five smaller chains only have pool rates from November 2025, and V4 only has six months of data.\n\nResearch notes\nHave it: daily_prices, pool_panel (borrowed_qty, supplied_qty, utilization, borrow_apr), protocol_chain_daily (revenue_usd, fees_usd, holders_revenue_usd), events.csv. Built since: h5_spread.csv (stETH yield vs. WETH borrow rate), the looped-borrowing proxy. Source found: DefiLlama stablecoins API (GHO id 118, aggregate supply), Aave subgraph liquidationCalls, FRED DTB3 (3-month T-bill, no key), regulatory event dates from the research outline (Part 3 notes). Cut, no source: active borrowers, AAVE market cap history, perp funding, bad debt, governance vote calendar.\n" + f"{REPO}/tree/{REPO_COMMIT}")

# ------------------------------------------------------------------ Part 3 slides

p3 = []
for s in fore[1:]:
    n = clone_slide(s, LIGHT_BG)
    footer(n, source_of(s))
    p3.append(n)
intro = fore[0].notes_slide.notes_text_frame.text if fore[0].has_notes_slide else ""
notes(p3[0], "Part 3 introduction. " + intro + "\n\n" + p3[0].notes_slide.notes_text_frame.text)
# The original title wraps into the subtitle; shorten it so every title fits on one line
for sh in p3[0].shapes:
    if sh.has_text_frame and sh.text_frame.text.startswith("Forecasting next-week"):
        replace_text(sh, "Next-week AAVE returns from lagged fundamentals")
    if sh.has_text_frame and "≈ 200 observations" in sh.text_frame.text:
        for r in sh.text_frame.paragraphs[1].runs:
            r.text = r.text.replace("≈ 200 observations", "≈ 200 weeks")
for sh in p3[1].shapes:
    if sh.has_text_frame and sh.text_frame.text.startswith("Walk-forward testing scores"):
        replace_text(sh, "Walk-forward tests score models on unseen weeks")
    if sh.has_text_frame and sh.text_frame.text in ("RMSE · MAE", "Directional accuracy", "Regime stability"):
        sh.width = Inches(2.15)

# ------------------------------------------------------------------ one voice across the deck
# Plainer wording on the Part 1 and Part 3 slides so the whole deck reads as one team's work.
# Numbers, charts and layout are unchanged. Keys must match the shape's full text exactly.

REWORD = {
    # slide 1
    "Why lending activity may contain information for token pricing":
        "Does Aave's lending business tell us anything about the token?",
    # Part 1: snapshot
    "Borrowing generates income the DAO can allocate": "Borrowers pay interest, and Aave keeps a cut",
    "Aave’s scale motivates the research. Retained fees show the economic resources at stake.":
        "Aave is big, and a slice of what borrowers pay stays with the protocol.",
    "Supplied assets": "Supplied",
    "Balances at 00:00 UTC on 14 Nov 2026": "As of midnight UTC, 14 Nov 2026",
    "Fees and retained revenue over 30 days": "Fees paid vs. revenue kept, last 30 days",
    "Revenue / gross fees": "Share Aave keeps",
    "DAO allocation is the next link\nbetween income and AAVE demand.":
        ["What the DAO does with it", "is what links it to the token."],
    "30 full UTC days ending 13 Nov 2026. Revenue / fees describes fee retention.":
        "30 full days ending 13 Nov 2026.",
    # Part 1: business economics
    "Rates and reserve factors change lending income": "Rates matter as much as loan size",
    "Ethereum v3 Core markets, 17 Oct to 15 Nov 2026. WETH carries 68% more debt than USDC but earns the same.":
        "Ethereum v3, 17 Oct to 15 Nov 2026. WETH has 68% more in loans than USDC but earns the same.",
    "Estimate = sum of daily debt × borrow APR × reserve factor ÷ 365":
        "Estimate = each day's loans × borrow rate × Aave's cut ÷ 365, added up",
    "Uses each day's average borrow rate and the reserve factor in force that day. Covers lending interest in these three reserves.":
        "We use each day's average rate and the reserve factor in force that day. Lending interest only.",
    "Excludes other fee streams and operating costs.": "Doesn't include other fees or Aave's own costs.",
    # Part 1: competitive position
    "Ethereum generated 82.5% of tracked revenue": "Ethereum brings in 82.5% of Aave's revenue",
    "Annual revenue across tracked chains, 15 Nov 2025 to 14 Nov 2026.":
        "Revenue by chain over the past year, 15 Nov 2025 to 14 Nov 2026.",
    "Lending protocol TVL on 14 Nov 2026 (USD bn)": "Biggest lending protocols by TVL, 14 Nov 2026 ($B)",
    "Chain concentration guides interpretation of the pool data and cross-chain aggregates.":
        "Since Ethereum dominates, we look most closely at its pools.",
    "$87.0M total across tracked chains": "$87.0M in total",
    # Part 1: tokenomics
    "Governance determines the link to AAVE demand": "Governance decides if revenue reaches AAVE",
    "AAVE governance influences risk parameters and the allocation of DAO resources.":
        "AAVE holders vote on risk settings and on how the DAO spends its money.",
    "What the token provides": "What holding AAVE gets you",
    "Voting and delegated governance": "A vote, directly or by delegating",
    "Collateral utility in eligible markets": "Use as collateral in some markets",
    "Influence over treasury allocation": "A say in how the treasury is spent",
    "Value capture depends on policy": "Whether holders benefit is a policy choice",
    "Protocol revenue can also fund reserves and expenses.": "Revenue can also go to reserves and running costs.",
    "Valuation multiples require consistent DAO revenue definitions and an explicit value-capture assumption.":
        "So a price-to-revenue multiple only makes sense if we say how much revenue actually reaches holders.",
    # Part 1: Babylon
    "Babylon could expand collateral and borrowing": "Babylon could bring native BTC into Aave",
    "The proposal links native BTC collateral with Aave V4 liquidity and a contingent token-purchase mechanism.":
        "A proposal to let people borrow on Aave V4 against real bitcoin, with part of the fees used to buy AAVE.",
    "New borrowing could generate qualifying fees.": "New borrowing would bring in new fees.",
    "Proof /\naccounting\ninterface": ["Proof", "layer", ""],
    "Revenue depends on activation and actual borrowing. Cross-chain liquidation adds execution risk.":
        "None of this counts until it goes live and people actually borrow. Liquidating across two chains adds risk.",
    # Part 1: research question
    "The data will test the economic argument": "So does it show up in the data?",
    "Borrowing has a link to lending income. Its information content for token returns is an empirical question.":
        "Borrowing clearly drives income. Whether it moves the token price is what we test.",
    "COMPARISONS WITH BTC / ETH": "TWO TESTS, BOTH CONTROLLING FOR BTC AND ETH",
    "Historical explanation": "Looking back",
    "Compare loan growth and TVL growth after controlling for BTC and ETH returns.":
        "Does loan growth explain past AAVE returns better than TVL growth?",
    "Next-week prediction": "Looking ahead",
    "Market-only vs. added fundamentals. Use lagged inputs and identical test weeks.":
        "Do lending numbers help predict next week's return beyond the market?",
    "The chart describes historical USD balances. Forecast comparisons determine whether fundamentals add predictive value.":
        "The chart is in dollars, so it moves with crypto prices. The tests use token-based numbers instead.",
    "Quarter-start snapshots in USD billions across tracked chains and versions.":
        "Start of each quarter, $ billions, all chains and versions.",
    # Part 3: forecast design
    "H4: lagged Aave fundamentals improve out-of-sample forecasts over naive and market-only benchmarks.":
        "Our bet (H4): last week's lending data forecast next week's return better than market data alone.",
    "FEATURES · ALL LAGGED, PROTOCOL BALANCES PRICE-ADJUSTED": "WHAT GOES IN · ALL FROM THE PRIOR WEEK, BALANCES IN TOKENS",
    "Zero or historical-mean forecast": "Guess zero, or the average",
    "OLS on lagged AAVE, BTC, ETH & momentum": "Regression on last week's AAVE, BTC, ETH",
    "M1 + Aave factors · OLS, Ridge, Lasso": "M1 plus Aave data · OLS, Ridge, Lasso",
    # Features trimmed to what we can source (team decision, Nov 2026)
    "Loans outstanding growth\nUtilization / APR\nNet supplied flows\nActive borrowers":
        ["Loans outstanding growth", "Utilization / APR", "Net supplied flows"],
    "Revenue & valuation": "Revenue",
    "Revenue surprise\nMarket cap / revenue\nGHO supply growth\nBuyback regime":
        ["Revenue surprise", "GHO supply growth", "Buyback regime"],
    "Leverage & governance": "Leverage",
    "Perp funding rate\nLiquidations, bad debt\nLooped borrowing\nGovernance votes":
        ["Liquidations", "stETH − WETH borrow spread"],
    # Part 3: testing
    "Success bar: M2 beats M1 on R²ₒₛ, the Diebold–Mariano test is significant, and the gain holds in more than one regime.":
        "It's a win if M2 beats M1 on unseen weeks, the gap is significant, and it holds in more than one kind of market.",
    "Tuning only inside each window": "Tuned only on past data",
    "Diebold–Mariano test (HAC): loans win if mean dₜ > 0 and significant. Same baseline, lags, folds and test weeks.":
        "A Diebold–Mariano test checks if the loans model's misses are significantly smaller. Everything else stays the same.",
    "Above 0 → beats the historical mean; even 1–2% is economically meaningful.":
        "Above 0 means we beat guessing the average. Even 1–2% matters for returns.",
    "Size of forecast errors against each benchmark": "How big the misses are",
    "Share of weeks with the right sign, compared with 50%": "How often we get the direction right (vs. 50%)",
    "Bull vs. bear; buyback active vs. paused": "Up and down markets; buybacks on and off",
    # Part 3: robustness
    "Robustness checks, limitations, and reading the results": "How we'll check it and read the results",
    "Interpretation is fixed in advance, so every outcome is informative and the conclusion cannot be fitted to the data.":
        "We decided in advance what each outcome would mean, so we can't bend the story to fit the data.",
    "Lending data is priced in slowly; borrowing activity gives investors an edge":
        "The market is slow to price in lending data, so it gives an edge",
    "AAVE trades as a high-beta crypto asset; fundamentals priced in within the week":
        "AAVE just trades like a riskier ETH; lending news is priced in within the week",
    "Weekly signal too noisy for the sample; market factors dominate":
        "Weekly data are too noisy for this sample; the market dominates",
}
RUN_EDITS = {  # mixed-format lines: replace runs one by one
    "Key test of H4:  M2 vs. M1  on identical test weeks. M1 vs. M0 checks market predictability; M3 vs. M2 checks nonlinearity.":
        ["The test that matters:  M2 vs. M1  ",
         "on the same weeks. M1 vs. M0 tests whether the market alone predicts anything."],
}


def set_paragraphs(shape, lines):
    paras = list(shape.text_frame.paragraphs)
    for p, line in zip(paras, lines):
        runs = list(p.runs)
        runs[0].text = line
        for r in runs[1:]:
            r._r.getparent().remove(r._r)
    for p in paras[len(lines):]:  # fewer lines than before: drop the rest
        p._p.getparent().remove(p._p)


team_slides = [fund[0]] + fund[1:] + p3
hits = set()
for sl in team_slides:
    for sh in sl.shapes:
        if not sh.has_text_frame:
            continue
        t = sh.text_frame.text
        if t in REWORD:
            new = REWORD[t]
            if isinstance(new, list):
                set_paragraphs(sh, new)
            else:
                replace_text(sh, new)
            hits.add(t)
        elif t in RUN_EDITS:
            for r, new in zip(sh.text_frame.paragraphs[0].runs, RUN_EDITS[t]):
                r.text = new
            hits.add(t)
missing = (set(REWORD) | set(RUN_EDITS)) - hits
assert not missing, f"rewording keys not found: {missing}"

# M3 (tree models) dropped by team decision, Nov 2026: remove its box and spread M0–M2 across the row.
shapes = {sh.name: sh for sh in p3[0].shapes}
for name in ("box-61", "text-62", "text-63", "text-64"):
    el = shapes[name]._element
    el.getparent().remove(el)
bw = (12.13 - 2 * 0.18) / 3
for i, (bx, label, title, desc) in enumerate([("box-49", "text-50", "text-51", "text-52"),
                                               ("box-53", "text-54", "text-55", "text-56"),
                                               ("box-57", "text-58", "text-59", "text-60")]):
    x0 = 0.60 + i * (bw + 0.18)
    shapes[bx].left, shapes[bx].width = Inches(x0), Inches(bw)
    shapes[label].left = Inches(x0 + 0.20)
    for n in (title, desc):
        shapes[n].left, shapes[n].width = Inches(x0 + 0.95), Inches(bw - 1.15)

PIPE = f"\n\nData pipeline\n{REPO}/tree/{REPO_COMMIT}"
TEAM_NOTES = [
    (fund[1], """Speaker script, approximately 35 seconds

Here's the scale we're talking about. On our snapshot date, Aave had about twenty-seven billion dollars supplied and eleven and a half billion lent out. Borrowers pay interest on those loans, and Aave keeps a slice. Over the last thirty days borrowers paid about forty million dollars in fees, and Aave kept about five point four million, roughly thirteen percent. What the DAO does with that money is what could connect the business to the token, which is the thread through the rest of the talk.

Research notes and sources
DefiLlama values at 00:00 UTC, 14 Nov 2026, via the pipeline. Fee window: 30 full UTC days ending 13 Nov. Supplied = TVL + borrowed. Plasma supplied balances are understated in DefiLlama."""),
    (fund[2], """Speaker script, approximately 45 seconds

Loan size isn't the whole story. These are the three biggest Ethereum pools. WETH has the most lent out, almost four billion dollars, about sixty-eight percent more than USDC. But all three earned Aave about the same, just under a million dollars each over thirty days. The reason is the rate: people borrowing ETH paid about two percent, while stablecoin borrowers paid about five. So when we look at lending, we need loans and rates together.

Research notes and sources
Pool panel, Ethereum v3 Core, 17 Oct to 15 Nov 2026, 30 days per reserve. Estimate = sum(loans x daily average borrow rate x reserve factor / 365). Lending interest only; excludes flash-loan, liquidation, GHO and partner fees and Aave's costs.
Correction: an earlier draft used the rate read once at midnight, which overstated USDC ($1.68M at 8.85%)."""),
    (fund[3], """Speaker script, approximately 30 seconds

Most of Aave's money comes from one place. Over the past year, Ethereum brought in eighty-two and a half percent of Aave's revenue, with Plasma, Arbitrum and Base well behind. On the left, for context, Aave is still the biggest lending protocol, with Morpho second. Because Ethereum dominates this much, it's where we look most closely when we get to the pool data.

Research notes and sources
DefiLlama revenue by chain, 15 Nov 2025 to 14 Nov 2026. Revenue = fees kept by the protocol. Competitor TVL: DefiLlama, 14 Nov 2026."""),
    (fund[4], """Speaker script, approximately 40 seconds

So how could any of this reach the token? AAVE holders vote: on risk settings, and on how the DAO spends its money. One option is buying back AAVE, which Aave did starting in April 2025, then paused on April nineteenth this year after the rsETH exploit. But revenue can also go to reserves or running costs. So when people value AAVE on a revenue multiple, they're making an assumption about how much of that revenue actually reaches holders, and we want to be upfront about that.

Research notes and sources
Policy history as of 14 Nov 2026. https://www.aave.com/docs/ecosystem/aave
https://governance.aave.com/t/arfc-pause-aave-buybacks/24686"""),
    (fund[5], """Speaker script, approximately 30 seconds

One thing that could change the picture: Babylon. There's a proposal, passed on November ninth, to let people borrow on Aave V4 against real bitcoin, not a wrapped version. New borrowing means new fees, and part of those would go to a fund that buys AAVE. But none of it counts until it's live and people actually use it, and liquidating across two chains adds real risk.

Research notes and sources
Proposal status as of 14 Nov 2026. https://governance.aave.com/t/arfc-onboard-native-btc-as-collateral-to-aave-v4-via-babylon-trustless-bitcoin-vaults/25845"""),
    (fund[6], """Speaker script, approximately 35 seconds

So borrowing clearly drives Aave's income. The open question is whether that shows up in the token price. We test it two ways, both after taking out what BTC and ETH explain. Looking back: does loan growth explain past AAVE returns better than TVL growth? Looking ahead: do lending numbers help predict next week's return? One note on the chart: it's in dollars, so it rises and falls with crypto prices. That's exactly the problem the next part deals with.

Research notes and sources
Quarter-start USD balances from protocol_chain_daily.csv, Jan 2024 to Oct 2026."""),
    (p3[0], """Speaker script, approximately 1 minute

Now the forecasting part. We're trying to predict next week's AAVE return using only what we know by Sunday midnight UTC, so nothing from the future leaks in. That's about two hundred weeks of data from 2023 on.

The inputs come in five groups: market data, which is our benchmark; lending activity, which is the main one; revenue; leverage; and macro and regulation. We only kept features we can actually get data for. Balances are measured in tokens, for the reason Abhinav just showed.

Then we build up three models: guess zero, use the market only, and add Aave data. The test that matters is the third against the second: does Aave data help beyond the market? We dropped tree models, since with about two hundred weeks they'd mostly overfit.

Research notes and sources
Research outline sections 3.2-3.3 and 5.1-5.2; Harré et al.; Cornelli et al. (2024); Ahmed & Aldasoro (2026); Hoang (2026). With about 200 weeks, collinear inputs are screened with VIF and Lasso selects. Tree models (Random Forest, XGBoost) were dropped as an overfitting risk. Features without a data source were cut; the stETH − WETH borrow spread (reports/h5_borrow_and_stake.md) stands in for looped borrowing."""),
    (p3[1], """Speaker script, approximately 1 minute

To score the models fairly, we only ever test on weeks they haven't seen. We train on 2023, test on the next quarter, then add that quarter to the training data and repeat, about eleven times through 2026.

For loans versus TVL, we build two models that are identical except one adds TVL growth and the other adds loan growth, and a Diebold-Mariano test tells us whether the loans model's misses are significantly smaller.

Our main score is out-of-sample R-squared: anything above zero beats just guessing the average, and even one or two percent matters for returns. We also look at the size of the misses, how often we get the direction right, and whether it holds in up and down markets.

Research notes and sources
Research outline section 1.3 (H2), sections 5.2-5.3; Campbell & Thompson (2008)."""),
    (p3[2], """Speaker script, approximately 1 minute

Last, how we'll stress-test it. We'll change one choice at a time: how we measure things, the time horizon, different market periods, and how we handle outliers, and see if the result survives.

On the right are the main risks and what we do about each. The biggest is that AAVE mostly moves with the crypto market, so every result is compared against the market-only model.

And we've written down in advance what each outcome means. If lending data win, the market is slow to price them in. If there's no difference, AAVE just trades like a riskier ETH. If they do worse, weekly data are too noisy. That way we can't bend the story after seeing the results.

Next steps are along the bottom.

Research notes and sources
Research outline sections 7.3-7.4 and 8.2; Hoang (2026); Harré et al. Regulatory events: enforcement (CFTC DeFi cases Sept 2023, Uniswap order Sept 2024) and clarity (MiCA, CLARITY and GENIUS Acts July 2025, SEC closing its Aave investigation 16 Dec 2025)."""),
]
for sl, body in TEAM_NOTES:
    notes(sl, body + PIPE)

# ------------------------------------------------------------------ order, page numbers

order = [fund[0], ag] + fund[1:] + [a, b, c, d] + p3
lst = prs.slides._sldIdLst
want = [str(s.slide_id) for s in order]  # read ids before touching the list
els = {el.get("id"): el for el in lst}
assert sorted(want) == sorted(els), "every slide must appear once in the order"
for el in list(lst):
    lst.remove(el)
for sid in want:
    lst.append(els[sid])

for i, s in enumerate(prs.slides, start=1):
    for sh in s.shapes:
        if sh.has_text_frame and re.fullmatch(r"\d{1,2}", sh.text_frame.text.strip()) and sh.top > Inches(7):
            replace_text(sh, f"{i:02d}")

# Make the theme font Aptos so text copied from Part 3 (which inherits the theme font) matches
theme = prs.slide_master.part.part_related_by("http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme")
xml = theme.blob.decode("utf-8")
xml = re.sub(r'(<a:(?:major|minor)Font><a:latin typeface=")[^"]*"', r'\1Aptos"', xml)
theme._blob = xml.encode("utf-8")

prs.core_properties.title = "Aave Fundamentals and AAVE Token Value"
prs.save(OUT)
print("saved", OUT, len(prs.slides), "slides")
