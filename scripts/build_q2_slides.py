"""
Build Q2 Labor Market Slide Deck
Generates presentation-quality charts and assembles PPTX
"""

import os
import io
import requests
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from matplotlib.patches import FancyArrowPatch
from datetime import datetime, timedelta
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt
import tempfile

# ── Design tokens ─────────────────────────────────────────────────────────────
NAVY   = RGBColor(0x1B, 0x2A, 0x4A)   # slide background / title bar
GOLD   = RGBColor(0x99, 0x7F, 0x3A)   # Penn gold accent
WHITE  = RGBColor(0xFF, 0xFF, 0xFF)
LTGRAY = RGBColor(0xF0, 0xF0, 0xF0)
MIDGRAY= RGBColor(0x88, 0x88, 0x88)
ACCENT = RGBColor(0x2E, 0x7D, 0xC9)   # steel blue for lines

SLIDE_W = Inches(13.33)
SLIDE_H = Inches(7.5)

# Chart color palette
C1 = "#1B2A4A"   # navy
C2 = "#2E7DC9"   # steel blue
C3 = "#997F3A"   # gold
C4 = "#C0392B"   # red (warning)
C5 = "#7F8C8D"   # gray

CHART_STYLE = {
    "figure.facecolor": "white",
    "axes.facecolor":   "white",
    "axes.edgecolor":   "#CCCCCC",
    "axes.grid":        True,
    "grid.color":       "#EEEEEE",
    "grid.linewidth":   0.8,
    "axes.spines.top":  False,
    "axes.spines.right":False,
    "font.family":      "sans-serif",
    "font.size":        13,
    "axes.titlesize":   15,
    "axes.labelsize":   12,
    "xtick.labelsize":  11,
    "ytick.labelsize":  11,
    "legend.fontsize":  11,
}

TMP = tempfile.mkdtemp()

# ── FRED helper ────────────────────────────────────────────────────────────────
def fred(series, start="2018-01-01"):
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}"
    r = requests.get(url, timeout=30)
    df = pd.read_csv(io.StringIO(r.text), parse_dates=["observation_date"], index_col="observation_date")
    df.index.name = "DATE"
    df.columns = [series]
    df = df[df.index >= start]
    df[series] = pd.to_numeric(df[series], errors="coerce")
    return df

# ── Fetch all data ─────────────────────────────────────────────────────────────
print("Fetching FRED data...")
UNRATE  = fred("UNRATE",  "2018-01-01")
U6RATE  = fred("U6RATE",  "2018-01-01")
EPOP    = fred("LNS12300060", "2018-01-01")   # prime-age EPOP
PAYEMS  = fred("PAYEMS",  "2018-01-01")
ICSA    = fred("ICSA",    "2020-01-01")       # initial claims
AHE     = fred("CES0500000003", "2018-01-01") # avg hourly earnings
ECI     = fred("CIU2010000000000I", "2018-01-01")
JOLTS   = fred("JTSJOL",  "2018-01-01")       # job openings
QUITS   = fred("JTSQUR",  "2018-01-01")       # quits rate
PCE     = fred("PCEPILFE","2018-01-01")       # core PCE price index
print("Data fetched.")

# Derived: nonfarm payroll MoM change
PAY_CH = PAYEMS.diff().rename(columns={"PAYEMS":"PAYEMS_CH"})
PAY_3M = PAY_CH.rolling(3).mean().rename(columns={"PAYEMS_CH":"PAY_3M"})

# Derived: AHE YoY
AHE_YOY = AHE.pct_change(12)*100
AHE_YOY.columns = ["AHE_YOY"]

# Derived: V/U ratio (openings / unemployed persons)
UNEMPLOY = fred("UNEMPLOY","2018-01-01")   # thousands unemployed
VU = (JOLTS["JTSJOL"] / UNEMPLOY["UNEMPLOY"]).rename("VU")

# Core PCE YoY
PCE_YOY = PCE.pct_change(12)*100
PCE_YOY.columns = ["PCE_YOY"]

# ── Chart factory ──────────────────────────────────────────────────────────────
def save_fig(fig, name):
    path = os.path.join(TMP, f"{name}.png")
    fig.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(fig)
    return path

def apply_style():
    for k, v in CHART_STYLE.items():
        try:
            plt.rcParams[k] = v
        except Exception:
            pass

apply_style()

SHADE_START = "2020-02-01"
SHADE_END   = "2020-04-01"

def shade_recession(ax, start="2020-02-01", end="2020-04-30"):
    ax.axvspan(pd.Timestamp(start), pd.Timestamp(end),
               color="#DDDDDD", alpha=0.6, zorder=0, label="COVID recession")

# ── Chart 1: U-3 and U-6 ──────────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(10, 5))
shade_recession(ax)
ax.plot(UNRATE.index, UNRATE["UNRATE"], color=C1, lw=2.2, label="U-3 (Headline)")
ax.plot(U6RATE.index, U6RATE["U6RATE"], color=C2, lw=2.2, linestyle="--", label="U-6 (Broad)")
ax.axhline(4.3, color=C4, lw=1.2, linestyle=":", alpha=0.8, label="Current U-3: 4.3%")
ax.set_ylabel("Unemployment Rate (%)")
ax.set_title("Headline and Broad Unemployment")
ax.legend(loc="upper right", framealpha=0.9)
ax.set_xlim(pd.Timestamp("2018-01-01"), None)
ax.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f%%"))
fig.tight_layout()
CH_URATE = save_fig(fig, "chart_urate")

# ── Chart 2: Prime-Age EPOP ───────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(10, 5))
shade_recession(ax)
ax.plot(EPOP.index, EPOP["LNS12300060"], color=C1, lw=2.2)
ax.axhline(80.9, color=C4, lw=1.2, linestyle=":", alpha=0.8, label="Current: 80.9%")
ax.axhline(80.5, color=C5, lw=1.0, linestyle="--", alpha=0.6, label="Jan 2020 peak: 80.5%")
ax.set_ylabel("Employment-Population Ratio (%)")
ax.set_title("Prime-Age (25-54) Employment-Population Ratio")
ax.legend(loc="lower right", framealpha=0.9)
ax.set_xlim(pd.Timestamp("2018-01-01"), None)
ax.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f%%"))
fig.tight_layout()
CH_EPOP = save_fig(fig, "chart_epop")

# ── Chart 3: Payroll MoM + 3M avg ────────────────────────────────────────────
df_pay = PAY_CH.join(PAY_3M).dropna()
df_pay = df_pay[df_pay.index >= "2022-01-01"]
fig, ax = plt.subplots(figsize=(10, 5))
ax.bar(df_pay.index, df_pay["PAYEMS_CH"], color=C2, alpha=0.5, width=20, label="Monthly change")
ax.plot(df_pay.index, df_pay["PAY_3M"], color=C1, lw=2.5, label="3-Month avg")
ax.axhline(100, color=C5, lw=1.0, linestyle="--", alpha=0.6, label="100k threshold")
ax.axhline(0, color="black", lw=0.8)
ax.set_ylabel("Thousands of Jobs")
ax.set_title("Nonfarm Payroll Growth (Monthly, 000s)")
ax.legend(loc="upper right", framealpha=0.9)
ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{int(x):,}"))
fig.tight_layout()
CH_PAYROLL = save_fig(fig, "chart_payroll")

# ── Chart 4: JOLTS Openings + V/U Ratio ──────────────────────────────────────
fig, ax1 = plt.subplots(figsize=(10, 5))
ax2 = ax1.twinx()
shade_recession(ax1)
jolts_plot = JOLTS[JOLTS.index >= "2018-01-01"]
vu_plot    = VU[VU.index >= "2018-01-01"]
ax1.plot(jolts_plot.index, jolts_plot["JTSJOL"]/1000, color=C1, lw=2.2, label="Job Openings (M, left)")
ax2.plot(vu_plot.index, vu_plot, color=C3, lw=2.2, linestyle="--", label="V/U Ratio (right)")
ax2.axhline(1.0, color=C4, lw=1.0, linestyle=":", alpha=0.8)
ax1.set_ylabel("Job Openings (Millions)")
ax2.set_ylabel("Vacancies-to-Unemployed Ratio")
ax1.set_title("Job Openings and Labor Market Tightness")
lines1, labels1 = ax1.get_legend_handles_labels()
lines2, labels2 = ax2.get_legend_handles_labels()
ax1.legend(lines1+lines2, labels1+labels2, loc="upper right", framealpha=0.9)
ax1.set_xlim(pd.Timestamp("2018-01-01"), None)
fig.tight_layout()
CH_JOLTS = save_fig(fig, "chart_jolts")

# ── Chart 5: Quits Rate ────────────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(10, 5))
shade_recession(ax)
quits_plot = QUITS[QUITS.index >= "2018-01-01"]
ax.plot(quits_plot.index, quits_plot["JTSQUR"], color=C1, lw=2.2)
ax.axhline(2.0, color=C4, lw=1.2, linestyle=":", label="Current: 2.0% (below pre-pandemic)")
ax.axhline(2.3, color=C5, lw=1.0, linestyle="--", alpha=0.7, label="Pre-pandemic avg (2018-19): ~2.3%")
ax.set_ylabel("Quits Rate (%)")
ax.set_title("Quits Rate -- Worker Confidence Signal")
ax.legend(loc="upper left", framealpha=0.9)
ax.set_xlim(pd.Timestamp("2018-01-01"), None)
ax.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f%%"))
fig.tight_layout()
CH_QUITS = save_fig(fig, "chart_quits")

# ── Chart 6: Wage Growth (AHE YoY) ───────────────────────────────────────────
fig, ax = plt.subplots(figsize=(10, 5))
shade_recession(ax)
ahe_plot = AHE_YOY[AHE_YOY.index >= "2018-01-01"]
ax.plot(ahe_plot.index, ahe_plot["AHE_YOY"], color=C1, lw=2.2, label="AHE YoY")
ax.axhline(3.71, color=C2, lw=1.2, linestyle=":", label="Current: 3.7%")
ax.axhline(3.5, color=C5, lw=1.0, linestyle="--", alpha=0.7, label="~Wage-inflation neutral (~3.5%)")
ax.set_ylabel("Year-over-Year Change (%)")
ax.set_title("Average Hourly Earnings -- Year-over-Year")
ax.legend(loc="upper right", framealpha=0.9)
ax.set_xlim(pd.Timestamp("2018-01-01"), None)
ax.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f%%"))
fig.tight_layout()
CH_WAGES = save_fig(fig, "chart_wages")

# ── Chart 7: Beveridge Curve (scatter: openings vs unemployment, 2019-present)
# Use JOLTS openings rate series
BVJ = fred("JTSJOR", "2019-01-01")   # openings rate
BVU = UNRATE[UNRATE.index >= "2019-01-01"]

# Align
bv = BVJ.join(BVU).dropna()
bv.columns = ["openings_rate", "unrate"]
bv["year"] = bv.index.year

fig, ax = plt.subplots(figsize=(9, 7))
sc = ax.scatter(bv["unrate"], bv["openings_rate"],
                c=bv.index.map(lambda d: (d - bv.index.min()).days),
                cmap="plasma", s=55, alpha=0.8, zorder=3)
cbar = fig.colorbar(sc, ax=ax, pad=0.02)
cbar.set_label("Time (older → newer)", fontsize=10)
# Label key dates
for lbl, dt in [("Jan 2020", "2020-01-01"), ("Mar 2022\n(peak tight)", "2022-03-01"),
                 ("Jan 2026\n(current)", bv.index[-1].strftime("%Y-%m-%d"))]:
    deltas = (bv.index - pd.Timestamp(dt))
    row = bv.iloc[deltas.map(lambda x: abs(x.total_seconds())).argsort()[0]]
    ax.annotate(lbl, xy=(row["unrate"], row["openings_rate"]),
                xytext=(row["unrate"]+0.15, row["openings_rate"]+0.15),
                fontsize=9, arrowprops=dict(arrowstyle="->", color="gray", lw=0.8))

ax.set_xlabel("Unemployment Rate (%)")
ax.set_ylabel("Job Openings Rate (%)")
ax.set_title("Beveridge Curve (2019-2026)")
ax.xaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f%%"))
ax.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f%%"))
fig.tight_layout()
CH_BEVERIDGE = save_fig(fig, "chart_beveridge")

# ── Chart 8: Initial Claims ────────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(10, 5))
icsa_plot = ICSA[ICSA.index >= "2022-01-01"]
ax.plot(icsa_plot.index, icsa_plot["ICSA"]/1000, color=C1, lw=1.5)
ax.axhline(220, color=C5, lw=1.0, linestyle="--", alpha=0.7, label="Alarm threshold: 250k")
ax.axhline(250, color=C4, lw=1.0, linestyle=":", alpha=0.8)
ax.set_ylabel("Initial Claims (Thousands, SA)")
ax.set_title("Initial Jobless Claims -- Weekly")
ax.legend(loc="upper right", framealpha=0.9)
fig.tight_layout()
CH_CLAIMS = save_fig(fig, "chart_claims")

print(f"All charts saved to: {TMP}")

# ── PPTX builder helpers ───────────────────────────────────────────────────────
def hex_rgb(r, g, b):
    return RGBColor(r, g, b)

def make_prs():
    prs = Presentation()
    prs.slide_width  = SLIDE_W
    prs.slide_height = SLIDE_H
    return prs

def blank_slide(prs):
    layout = prs.slide_layouts[6]   # completely blank
    return prs.slides.add_slide(layout)

def add_rect(slide, l, t, w, h, fill_rgb, line_rgb=None):
    from pptx.util import Inches
    shape = slide.shapes.add_shape(
        1,  # MSO_SHAPE_TYPE.RECTANGLE
        Inches(l), Inches(t), Inches(w), Inches(h)
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_rgb
    shape.line.fill.background() if line_rgb is None else None
    if line_rgb:
        shape.line.color.rgb = line_rgb
    return shape

def add_textbox(slide, text, l, t, w, h,
                font_size=18, bold=False, color=WHITE,
                align=PP_ALIGN.LEFT, word_wrap=True):
    txb = slide.shapes.add_textbox(Inches(l), Inches(t), Inches(w), Inches(h))
    tf  = txb.text_frame
    tf.word_wrap = word_wrap
    p   = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.size = Pt(font_size)
    run.font.bold = bold
    run.font.color.rgb = color
    return txb

def add_image(slide, img_path, l, t, w, h):
    slide.shapes.add_picture(img_path, Inches(l), Inches(t), Inches(w), Inches(h))

def add_bullet_box(slide, bullets, l, t, w, h, font_size=16, color=WHITE):
    """Add a bullet list textbox."""
    txb = slide.shapes.add_textbox(Inches(l), Inches(t), Inches(w), Inches(h))
    tf  = txb.text_frame
    tf.word_wrap = True
    for i, bullet in enumerate(bullets):
        if i == 0:
            p = tf.paragraphs[0]
        else:
            p = tf.add_paragraph()
        p.text = bullet
        p.level = 0
        for run in p.runs:
            run.font.size  = Pt(font_size)
            run.font.color.rgb = color

# ── Header bar helper ──────────────────────────────────────────────────────────
def header_bar(slide, title, subtitle=None):
    """Navy bar at top with white title text."""
    add_rect(slide, 0, 0, 13.33, 1.2, NAVY)
    add_textbox(slide, title,
                l=0.3, t=0.1, w=12.5, h=0.7,
                font_size=28, bold=True, color=WHITE)
    if subtitle:
        add_textbox(slide, subtitle,
                    l=0.3, t=0.75, w=12.5, h=0.45,
                    font_size=15, bold=False, color=RGBColor(0xCC,0xCC,0xCC))
    # Gold rule under header
    add_rect(slide, 0, 1.18, 13.33, 0.06, GOLD)

def footer_bar(slide, text="Penn Economics -- Fed Challenge 2026"):
    add_rect(slide, 0, 7.25, 13.33, 0.25, NAVY)
    add_textbox(slide, text, 0.3, 7.26, 12.7, 0.22,
                font_size=10, color=RGBColor(0xAA,0xAA,0xAA), align=PP_ALIGN.LEFT)

# ── Build presentation ─────────────────────────────────────────────────────────
prs = make_prs()

# ── SLIDE 1: Title ─────────────────────────────────────────────────────────────
sl = blank_slide(prs)
add_rect(sl, 0, 0, 13.33, 7.5, NAVY)
add_rect(sl, 0, 3.2, 13.33, 0.08, GOLD)
add_textbox(sl, "LABOR MARKET INDICATORS",
            l=0.5, t=1.5, w=12.3, h=1.0,
            font_size=42, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
add_textbox(sl, "and Monetary Policy Implications",
            l=0.5, t=2.4, w=12.3, h=0.7,
            font_size=26, bold=False, color=RGBColor(0xCC,0xCC,0xCC), align=PP_ALIGN.CENTER)
add_textbox(sl, "Penn Economics  |  Fed Challenge 2026  |  March 2026",
            l=0.5, t=3.6, w=12.3, h=0.5,
            font_size=15, color=RGBColor(0xAA,0xAA,0xAA), align=PP_ALIGN.CENTER)
add_textbox(sl, "Data: BLS, BEA, Federal Reserve, FRED  |  As of Feb 2026",
            l=0.5, t=4.15, w=12.3, h=0.4,
            font_size=13, color=RGBColor(0x77,0x77,0x77), align=PP_ALIGN.CENTER)

# ── SLIDE 2: Thesis / Key Message ─────────────────────────────────────────────
sl = blank_slide(prs)
add_rect(sl, 0, 0, 13.33, 7.5, RGBColor(0xF7,0xF7,0xF7))
header_bar(sl, "The Labor Market: Low-Hire, Low-Fire",
           subtitle="A cooling market that hasn't broken -- yet")
footer_bar(sl)

bullets = [
    "U-3 unemployment: 4.3%  --  elevated but not recessionary",
    "Payroll 3-month average: +73k  --  well below 2023 pace of ~200k",
    "Job openings (JOLTS): 6.54M, V/U ratio now <1.0  --  labor market no longer tight",
    "Quits rate: 2.0%  --  below pre-pandemic average, workers not confident",
    "Prime-age EPOP: 80.9%  --  above pre-COVID peak, supply-side is healthy",
    "Beveridge Curve: at the inflection point -- further tightening = rising unemployment",
    "Policy read: labor market weakening gradually; Fed cannot afford to be behind",
]
add_bullet_box(sl, bullets, l=0.5, t=1.5, w=12.0, h=5.0,
               font_size=18, color=RGBColor(0x1B,0x2A,0x4A))

# ── SLIDE 3: Unemployment ─────────────────────────────────────────────────────
sl = blank_slide(prs)
add_rect(sl, 0, 0, 13.33, 7.5, RGBColor(0xF7,0xF7,0xF7))
header_bar(sl, "Unemployment: Gradual Rise, Not Recession Signal",
           subtitle="U-3 at 4.3%; U-6 at 8.0% -- gap stable")
footer_bar(sl)
add_image(sl, CH_URATE, l=0.4, t=1.3, w=8.5, h=5.5)
add_bullet_box(sl, [
    "U-3 rose from 3.4% (Apr 2023) to 4.3%",
    "Sahm Rule triggered but distorted by supply expansion",
    "U-6 gap (8.0% - 4.3% = 3.7pp) stable, not widening",
    "Benchmark revision: -898k from Mar 2024 payrolls (2nd-largest on record)",
    "Risk: low-hire environment can tip to layoffs quickly",
], l=9.1, t=1.4, w=4.0, h=5.4, font_size=14, color=RGBColor(0x22,0x22,0x22))

# ── SLIDE 4: Prime-Age EPOP ───────────────────────────────────────────────────
sl = blank_slide(prs)
add_rect(sl, 0, 0, 13.33, 7.5, RGBColor(0xF7,0xF7,0xF7))
header_bar(sl, "Prime-Age EPOP: Labor Supply Healthy, Demand Softening",
           subtitle="80.9% -- above Jan 2020 peak")
footer_bar(sl)
add_image(sl, CH_EPOP, l=0.4, t=1.3, w=8.5, h=5.5)
add_bullet_box(sl, [
    "Prime-age EPOP (25-54): 80.9%",
    "Exceeds pre-pandemic peak of 80.5%",
    "Immigration added supply in 2023-24 but impact uncertain going forward (DOGE, enforcement)",
    "Implication: unemployment rise is demand-driven, not supply distortion",
    "Pandemic retirees unlikely to return -- little upside to participation",
], l=9.1, t=1.4, w=4.0, h=5.4, font_size=14, color=RGBColor(0x22,0x22,0x22))

# ── SLIDE 5: Payroll momentum ─────────────────────────────────────────────────
sl = blank_slide(prs)
add_rect(sl, 0, 0, 13.33, 7.5, RGBColor(0xF7,0xF7,0xF7))
header_bar(sl, "Payroll Growth: Momentum Has Stalled",
           subtitle="3-month average: +73k -- down from ~200k in 2023")
footer_bar(sl)
add_image(sl, CH_PAYROLL, l=0.4, t=1.3, w=8.5, h=5.5)
add_bullet_box(sl, [
    "Jan 2026: +130k (heavily concentrated in healthcare/construction)",
    "3M avg: +73k -- below breakeven (~100k) for stable unemployment",
    "Benchmark revision cut 898k from prior year (BLS vs ADP divergence)",
    "DOGE: ~317k federal workers separated in Q1 2026",
    "Feb 2026 jobs report (Mar 6): critical signal -- watch for <50k",
], l=9.1, t=1.4, w=4.0, h=5.4, font_size=14, color=RGBColor(0x22,0x22,0x22))

# ── SLIDE 6: JOLTS + V/U ──────────────────────────────────────────────────────
sl = blank_slide(prs)
add_rect(sl, 0, 0, 13.33, 7.5, RGBColor(0xF7,0xF7,0xF7))
header_bar(sl, "Job Openings and Labor Market Tightness",
           subtitle="V/U ratio now below 1.0 -- labor market no longer tight by any standard")
footer_bar(sl)
add_image(sl, CH_JOLTS, l=0.4, t=1.3, w=8.5, h=5.5)
add_bullet_box(sl, [
    "JOLTS openings: 6.54M (down from 12M peak, Mar 2022)",
    "V/U ratio: ~0.9 -- below 1.0 for first time since 2020",
    "At V/U < 1: each job seeker has <1 opening to compete for",
    "Benigno-Eggertsson: Phillips Curve kinks here -- further cooling = faster unemployment rise",
    "Hires rate also declining: low-hire, low-fire = frozen market",
], l=9.1, t=1.4, w=4.0, h=5.4, font_size=14, color=RGBColor(0x22,0x22,0x22))

# ── SLIDE 7: Beveridge Curve ──────────────────────────────────────────────────
sl = blank_slide(prs)
add_rect(sl, 0, 0, 13.33, 7.5, RGBColor(0xF7,0xF7,0xF7))
header_bar(sl, "Beveridge Curve: At the Inflection Point",
           subtitle="Descending to the flatter, more elastic portion of the curve")
footer_bar(sl)
add_image(sl, CH_BEVERIDGE, l=0.5, t=1.3, w=7.8, h=5.5)
add_bullet_box(sl, [
    "2022 peak: openings 7%+, unemployment 3.5% (far upper-left)",
    "2023-24 descent: openings fell sharply, unemployment barely moved (soft landing path)",
    "2025-26: now in flatter region -- further declines in openings met with larger unemployment increases",
    "Inflection point = soft landing window is narrowing",
    "Policy implication: Fed must not over-tighten from here",
], l=8.5, t=1.4, w=4.6, h=5.4, font_size=14, color=RGBColor(0x22,0x22,0x22))

# ── SLIDE 8: Quits Rate ───────────────────────────────────────────────────────
sl = blank_slide(prs)
add_rect(sl, 0, 0, 13.33, 7.5, RGBColor(0xF7,0xF7,0xF7))
header_bar(sl, "Quits Rate: Worker Confidence Has Faded",
           subtitle="2.0% -- below pre-pandemic average, workers fear job loss")
footer_bar(sl)
add_image(sl, CH_QUITS, l=0.4, t=1.3, w=8.5, h=5.5)
add_bullet_box(sl, [
    "Quits rate: 2.0% (was 3.0% at 2022 'Great Resignation' peak)",
    "Pre-pandemic avg (2018-19): ~2.3%",
    "Workers quit to take better jobs -- low quits = workers locked in",
    "Consistent with 'low-hire, low-fire': frozen labor market",
    "NY Fed SCE (Aug 2024): share expecting unemployment in 4M was highest since 2014",
], l=9.1, t=1.4, w=4.0, h=5.4, font_size=14, color=RGBColor(0x22,0x22,0x22))

# ── SLIDE 9: Wage Growth ──────────────────────────────────────────────────────
sl = blank_slide(prs)
add_rect(sl, 0, 0, 13.33, 7.5, RGBColor(0xF7,0xF7,0xF7))
header_bar(sl, "Wage Growth: Easing but Still Above Neutral",
           subtitle="AHE: 3.7% YoY  |  ECI: 3.36%  |  Target-consistent ~3.5%")
footer_bar(sl)
add_image(sl, CH_WAGES, l=0.4, t=1.3, w=8.5, h=5.5)
add_bullet_box(sl, [
    "AHE YoY: 3.71% -- down from 5.9% peak (Mar 2022)",
    "ECI: 3.36% -- historically consistent with ~2% PCE",
    "Unit labor cost = wage growth minus productivity growth",
    "If productivity: 1.5-2.0%, then real ULC pressure: ~1.7-2.2% -- manageable",
    "Risk: AI productivity gains could allow faster wage growth without inflation",
    "Services inflation (3.7% YoY) still elevated -- wage-price stickiness",
], l=9.1, t=1.4, w=4.0, h=5.4, font_size=14, color=RGBColor(0x22,0x22,0x22))

# ── SLIDE 10: Initial Claims ──────────────────────────────────────────────────
sl = blank_slide(prs)
add_rect(sl, 0, 0, 13.33, 7.5, RGBColor(0xF7,0xF7,0xF7))
header_bar(sl, "Initial Claims: Still Contained, But Watch DOGE",
           subtitle="Weekly claims: ~215-220k -- calm, but structural risk emerging")
footer_bar(sl)
add_image(sl, CH_CLAIMS, l=0.4, t=1.3, w=8.5, h=5.5)
add_bullet_box(sl, [
    "Initial claims: ~215-220k -- consistent with soft landing so far",
    "Alarm zone: sustained >250k would indicate labor market breaking",
    "DOGE separations (~317k) may not appear as claims (contractors, voluntary)",
    "Watch for spill-over to private sector as federal spending falls",
    "Continuing claims also elevated -- harder to find new jobs once unemployed",
], l=9.1, t=1.4, w=4.0, h=5.4, font_size=14, color=RGBColor(0x22,0x22,0x22))

# ── SLIDE 11: Transmission to Inflation ───────────────────────────────────────
sl = blank_slide(prs)
add_rect(sl, 0, 0, 13.33, 7.5, RGBColor(0xF7,0xF7,0xF7))
header_bar(sl, "Labor Market Inflation Transmission",
           subtitle="Wage growth -> unit labor costs -> services inflation -> core PCE")
footer_bar(sl)

# Mechanism diagram using textboxes
boxes = [
    (0.4,  2.5, "Wage Growth\n(AHE 3.7%)"),
    (3.3,  2.5, "Unit Labor\nCosts"),
    (6.2,  2.5, "Services\nInflation 3.7%"),
    (9.1,  2.5, "Core PCE\n3.0%"),
]
box_style_color = RGBColor(0x2E, 0x7D, 0xC9)
for x, y, lbl in boxes:
    add_rect(sl, x, y, 2.5, 1.2, box_style_color)
    add_textbox(sl, lbl, x+0.05, y+0.1, 2.4, 1.1,
                font_size=14, bold=True, color=WHITE, align=PP_ALIGN.CENTER)

# Arrows
for xi in [2.95, 5.85, 8.75]:
    add_textbox(sl, "->", xi, 2.9, 0.4, 0.5, font_size=22, bold=True,
                color=RGBColor(0x99,0x7F,0x3A), align=PP_ALIGN.CENTER)

add_textbox(sl, "minus Productivity Growth (~1.5-2.0%)",
            l=2.5, t=3.9, w=4.0, h=0.4, font_size=12,
            color=RGBColor(0x77,0x77,0x77), align=PP_ALIGN.CENTER)

add_bullet_box(sl, [
    "Shelter CPI: 3.58% YoY (lagged measure; new leases near pre-pandemic levels)",
    "Supercore PCE (services ex-housing, ex-energy): re-accelerating in recent months",
    "AHE-driven services sticky: healthcare, education, restaurant wages slow to adjust",
    "Phillips Curve: weakening labor market -> less upward wage pressure -> disinflationary",
    "Key: soft labor market is the primary disinflationary force for services",
], l=0.5, t=4.3, w=12.3, h=2.7, font_size=15, color=RGBColor(0x22,0x22,0x22))

# ── SLIDE 12: Policy Implications ─────────────────────────────────────────────
sl = blank_slide(prs)
add_rect(sl, 0, 0, 13.33, 7.5, NAVY)
header_bar(sl, "Policy Implications",
           subtitle="What the labor data says about the path of rates")
footer_bar(sl)

# Two-column table
add_rect(sl, 0.4, 1.4, 5.9, 0.5, RGBColor(0x2E,0x7D,0xC9))
add_textbox(sl, "If Feb Jobs > +200k", 0.4, 1.4, 5.9, 0.5,
            font_size=16, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
add_rect(sl, 7.0, 1.4, 5.9, 0.5, RGBColor(0xC0,0x39,0x2B))
add_textbox(sl, "If Feb Jobs < +75k", 7.0, 1.4, 5.9, 0.5,
            font_size=16, bold=True, color=WHITE, align=PP_ALIGN.CENTER)

hawk_bullets = [
    "Strong supply-side signal (not just demand)",
    "Labor market resilience allows patience",
    "Fed holds at 3.50-3.75% through June",
    "Waller 'coin flip' resolves hawkish",
    "Watch for upward core PCE revision",
]
dove_bullets = [
    "DOGE + trade shock feeding through",
    "Payroll trend breaks 100k floor",
    "March cut becomes likely (-25bp)",
    "Forward guidance shifts to 3+ cuts in 2026",
    "Balance of risks tilted firmly to downside",
]
add_bullet_box(sl, hawk_bullets, 0.4, 2.0, 5.9, 3.5, font_size=15, color=WHITE)
add_bullet_box(sl, dove_bullets, 7.0, 2.0, 5.9, 3.5, font_size=15, color=WHITE)

add_rect(sl, 0.4, 5.8, 12.5, 0.08, GOLD)
add_textbox(sl,
    "Base case: Fed holds March 17-18, cuts June if labor softness persists. Balance of risks tilted to the downside.",
    l=0.4, t=5.9, w=12.5, h=0.6, font_size=15, bold=False,
    color=RGBColor(0xCC,0xCC,0xCC), align=PP_ALIGN.CENTER)

# ── SLIDE 13: Watchlist ────────────────────────────────────────────────────────
sl = blank_slide(prs)
add_rect(sl, 0, 0, 13.33, 7.5, RGBColor(0xF7,0xF7,0xF7))
header_bar(sl, "Key Watchlist Items",
           subtitle="What would change the labor market narrative")
footer_bar(sl)
watchlist = [
    "Mar 6  -- Feb 2026 Nonfarm Payrolls: key signal for March FOMC decision",
    "Mar 11 -- Feb 2026 CPI: services ex-housing re-acceleration vs. moderation",
    "Mar 17-18 -- FOMC meeting: hold expected but guidance crucial",
    "Apr 1  -- Mar 2026 Payrolls: DOGE impact fully visible by then",
    "JOLTS Feb openings: watch for V/U ratio sustained below 0.9",
    "Initial claims: watch for sustained break above 250k",
    "ECI Q1 2026 (late Apr): definitive wage trend reading",
    "What would change our view: Feb payrolls >200k + ECI re-acceleration -> hold through H2 2026",
]
add_bullet_box(sl, watchlist, 0.5, 1.4, 12.3, 5.5, font_size=17,
               color=RGBColor(0x1B,0x2A,0x4A))

# ── Save ───────────────────────────────────────────────────────────────────────
OUT = r"c:\Users\baile\OneDrive - PennO365\Projects\GITHUB\fedchallenge\q2_labor_market_slides.pptx"
prs.save(OUT)
print(f"\nSlide deck saved: {OUT}")
print(f"Slides: {len(prs.slides)}")
