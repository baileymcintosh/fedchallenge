"""
Generate chart assets for Q2 LaTeX beamer deck.
Saves PNGs to slides_assets/ for \includegraphics references.
"""

import os, io, requests
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker

OUTDIR = r"c:\Users\baile\OneDrive - PennO365\Projects\GITHUB\fedchallenge\slides_assets"
os.makedirs(OUTDIR, exist_ok=True)

# ── Design ─────────────────────────────────────────────────────────────────────
C1 = "#1B2A4A"   # navy
C2 = "#2E7DC9"   # steel blue
C3 = "#997F3A"   # gold
C4 = "#C0392B"   # red
C5 = "#888888"   # gray

BASE = {
    "figure.facecolor": "white",
    "axes.facecolor":   "white",
    "axes.edgecolor":   "#CCCCCC",
    "axes.grid":        True,
    "grid.color":       "#EEEEEE",
    "grid.linewidth":   0.7,
    "axes.spines.top":  False,
    "axes.spines.right":False,
    "font.family":      "sans-serif",
    "font.size":        12,
    "axes.titlesize":   13,
    "axes.labelsize":   11,
    "xtick.labelsize":  10,
    "ytick.labelsize":  10,
    "legend.fontsize":  10,
}
for k, v in BASE.items():
    try: plt.rcParams[k] = v
    except Exception: pass

def fred(series, start="2018-01-01"):
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}"
    r = requests.get(url, timeout=30)
    df = pd.read_csv(io.StringIO(r.text), parse_dates=["observation_date"],
                     index_col="observation_date")
    df.index.name = "DATE"
    df.columns = [series]
    df = df[df.index >= start]
    df[series] = pd.to_numeric(df[series], errors="coerce")
    return df

def save(fig, name):
    path = os.path.join(OUTDIR, f"{name}.png")
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    print(f"  saved: {name}.png")
    return path

def shade(ax):
    ax.axvspan(pd.Timestamp("2020-02-01"), pd.Timestamp("2020-04-30"),
               color="#DDDDDD", alpha=0.6, zorder=0)

# ── Fetch ──────────────────────────────────────────────────────────────────────
print("Fetching data...")
UNRATE   = fred("UNRATE")
U6RATE   = fred("U6RATE")
EPOP     = fred("LNS12300060")
PAYEMS   = fred("PAYEMS")
AHE      = fred("CES0500000003")
JOLTS    = fred("JTSJOL")
QUITS    = fred("JTSQUR")
UNEMPLOY = fred("UNEMPLOY")
BVJ      = fred("JTSJOR", "2019-01-01")
PCE_IDX  = fred("PCEPILFE")

PAY_CH = PAYEMS.diff().rename(columns={"PAYEMS":"CH"})
PAY_3M = PAY_CH.rolling(3).mean().rename(columns={"CH":"M3"})
AHE_YY = (AHE.pct_change(12)*100).rename(columns={"CES0500000003":"AHE_YY"})
VU      = (JOLTS["JTSJOL"] / UNEMPLOY["UNEMPLOY"]).rename("VU")
print("Done.\n")

# ─────────────────────────────────────────────────────────────────────────────
# Chart A: U-3 / U-6 side by side with prime-age EPOP  (landscape 2-panel)
# ─────────────────────────────────────────────────────────────────────────────
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 4.5))

shade(ax1)
ax1.plot(UNRATE.index, UNRATE["UNRATE"], color=C1, lw=2.0, label="U-3 Headline")
ax1.plot(U6RATE.index, U6RATE["U6RATE"], color=C2, lw=2.0, ls="--", label="U-6 Broad")
ax1.axhline(4.3, color=C4, lw=1.0, ls=":", alpha=0.8)
ax1.annotate("4.3% (current)", xy=(pd.Timestamp("2026-01-01"), 4.3),
             xytext=(pd.Timestamp("2023-01-01"), 5.2),
             arrowprops=dict(arrowstyle="->", color=C4, lw=0.8), fontsize=9, color=C4)
ax1.set_xlim(pd.Timestamp("2018-01-01"), None)
ax1.set_title("Headline & Broad Unemployment")
ax1.set_ylabel("Rate (%)")
ax1.legend(loc="upper right")
ax1.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f%%"))

shade(ax2)
ax2.plot(EPOP.index, EPOP["LNS12300060"], color=C1, lw=2.0)
ax2.axhline(80.9, color=C4, lw=1.0, ls=":", alpha=0.8)
ax2.axhline(80.5, color=C5, lw=1.0, ls="--", alpha=0.7)
ax2.annotate("80.9% (current)", xy=(pd.Timestamp("2026-01-01"), 80.9),
             xytext=(pd.Timestamp("2022-01-01"), 79.0),
             arrowprops=dict(arrowstyle="->", color=C4, lw=0.8), fontsize=9, color=C4)
ax2.annotate("80.5%\nJan 2020\npeak", xy=(pd.Timestamp("2020-01-01"), 80.5),
             xytext=(pd.Timestamp("2019-01-01"), 78.5),
             arrowprops=dict(arrowstyle="->", color=C5, lw=0.8), fontsize=8, color=C5)
ax2.set_xlim(pd.Timestamp("2018-01-01"), None)
ax2.set_title("Prime-Age (25-54) EPOP")
ax2.set_ylabel("Emp-Pop Ratio (%)")
ax2.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f%%"))

fig.tight_layout(pad=2.0)
save(fig, "chart_urate_epop")

# ─────────────────────────────────────────────────────────────────────────────
# Chart B: Payroll momentum + JOLTS/V-U  (2-panel landscape)
# ─────────────────────────────────────────────────────────────────────────────
pay  = PAY_CH.join(PAY_3M).dropna()
pay  = pay[pay.index >= "2022-01-01"]

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 4.5))

ax1.bar(pay.index, pay["CH"], color=C2, alpha=0.45, width=20, label="Monthly")
ax1.plot(pay.index, pay["M3"], color=C1, lw=2.2, label="3-Month avg")
ax1.axhline(100, color=C5, lw=1.0, ls="--", alpha=0.7)
ax1.annotate("+73k (3M avg)", xy=(pay.index[-2], pay["M3"].iloc[-2]),
             xytext=(pay.index[-6], 170),
             arrowprops=dict(arrowstyle="->", color=C1, lw=0.8), fontsize=9)
ax1.axhline(0, color="black", lw=0.6)
ax1.set_title("Nonfarm Payroll Growth (000s)")
ax1.set_ylabel("Thousands of Jobs")
ax1.legend(loc="upper right")
ax1.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{int(x):,}"))

j_plot = JOLTS[JOLTS.index >= "2018-01-01"]
vu_plot = VU[VU.index >= "2018-01-01"]
ax3 = ax2.twinx()
shade(ax2)
ax2.plot(j_plot.index, j_plot["JTSJOL"]/1000, color=C1, lw=2.0, label="Openings (M, left)")
ax3.plot(vu_plot.index, vu_plot, color=C3, lw=2.0, ls="--", label="V/U ratio (right)")
ax3.axhline(1.0, color=C4, lw=0.9, ls=":", alpha=0.8)
ax3.annotate("V/U < 1.0\nnow", xy=(vu_plot.index[-1], vu_plot.iloc[-1]),
             xytext=(pd.Timestamp("2023-01-01"), 0.7),
             arrowprops=dict(arrowstyle="->", color=C4, lw=0.8), fontsize=9, color=C4)
ax2.set_title("Job Openings & V/U Ratio")
ax2.set_ylabel("Job Openings (Millions)")
ax3.set_ylabel("V/U Ratio")
lines = ax2.get_lines() + ax3.get_lines()
labels = [l.get_label() for l in lines]
ax2.legend(lines, labels, loc="upper right")

fig.tight_layout(pad=2.0)
save(fig, "chart_payroll_jolts")

# ─────────────────────────────────────────────────────────────────────────────
# Chart C: Beveridge Curve (standalone, tall)
# ─────────────────────────────────────────────────────────────────────────────
bv  = BVJ.join(UNRATE[UNRATE.index >= "2019-01-01"]).dropna()
bv.columns = ["openings_rate", "unrate"]

fig, ax = plt.subplots(figsize=(7, 6))
sc = ax.scatter(bv["unrate"], bv["openings_rate"],
                c=bv.index.map(lambda d: (d - bv.index.min()).days),
                cmap="plasma_r", s=60, alpha=0.85, zorder=3)
cbar = fig.colorbar(sc, ax=ax, pad=0.02, shrink=0.85)
cbar.set_label("Time (light=older, dark=2026)", fontsize=9)

for lbl, dt, offset in [
    ("Jan\n2020", "2020-01-01", (+0.20, +0.25)),
    ("Mar 2022\n(peak)", "2022-03-01", (-0.55, +0.30)),
    ("Jan 2026\n(current)", bv.index[-1].strftime("%Y-%m-%d"), (+0.15, -0.45)),
]:
    deltas = bv.index - pd.Timestamp(dt)
    idx = deltas.map(lambda x: abs(x.total_seconds())).argsort()[0]
    row = bv.iloc[idx]
    ax.annotate(lbl, xy=(row["unrate"], row["openings_rate"]),
                xytext=(row["unrate"]+offset[0], row["openings_rate"]+offset[1]),
                fontsize=9, color=C1,
                arrowprops=dict(arrowstyle="->", color=C5, lw=0.8))

ax.set_xlabel("Unemployment Rate (%)")
ax.set_ylabel("Job Openings Rate (%)")
ax.set_title("Beveridge Curve (2019 - 2026)")
ax.xaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f%%"))
ax.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f%%"))
fig.tight_layout()
save(fig, "chart_beveridge")

# ─────────────────────────────────────────────────────────────────────────────
# Chart D: Wages + Quits  (2-panel)
# ─────────────────────────────────────────────────────────────────────────────
ahe_plot   = AHE_YY[AHE_YY.index >= "2018-01-01"]
quits_plot = QUITS[QUITS.index >= "2018-01-01"]

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 4.5))

shade(ax1)
ax1.plot(ahe_plot.index, ahe_plot["AHE_YY"], color=C1, lw=2.0)
ax1.axhline(3.71, color=C2, lw=1.0, ls=":", alpha=0.9)
ax1.axhline(3.5,  color=C5, lw=1.0, ls="--", alpha=0.7)
ax1.annotate("3.7% (current)", xy=(ahe_plot.index[-1], 3.71),
             xytext=(pd.Timestamp("2022-06-01"), 4.5),
             arrowprops=dict(arrowstyle="->", color=C2, lw=0.8), fontsize=9, color=C2)
ax1.annotate("~3.5%\nneutral", xy=(pd.Timestamp("2023-06-01"), 3.5),
             xytext=(pd.Timestamp("2020-06-01"), 2.5),
             arrowprops=dict(arrowstyle="->", color=C5, lw=0.8), fontsize=9, color=C5)
ax1.set_title("Avg Hourly Earnings YoY")
ax1.set_ylabel("Year-over-Year (%)")
ax1.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f%%"))
ax1.set_xlim(pd.Timestamp("2018-01-01"), None)

shade(ax2)
ax2.plot(quits_plot.index, quits_plot["JTSQUR"], color=C1, lw=2.0)
ax2.axhline(2.0, color=C4, lw=1.0, ls=":", alpha=0.8)
ax2.axhline(2.3, color=C5, lw=1.0, ls="--", alpha=0.7)
ax2.annotate("2.0%\n(current)", xy=(quits_plot.index[-1], 2.0),
             xytext=(pd.Timestamp("2022-01-01"), 1.7),
             arrowprops=dict(arrowstyle="->", color=C4, lw=0.8), fontsize=9, color=C4)
ax2.set_title("Quits Rate -- Worker Confidence")
ax2.set_ylabel("Quits Rate (%)")
ax2.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f%%"))
ax2.set_xlim(pd.Timestamp("2018-01-01"), None)

fig.tight_layout(pad=2.0)
save(fig, "chart_wages_quits")

print(f"\nAll assets saved to:\n  {OUTDIR}")
