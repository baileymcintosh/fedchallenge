from pathlib import Path
import textwrap

import nbformat as nbf
from nbclient import NotebookClient


ROOT = Path(__file__).resolve().parent
NOTEBOOK_PATH = ROOT / "macro_walkthrough.ipynb"


def md(text: str):
    return nbf.v4.new_markdown_cell(textwrap.dedent(text).strip() + "\n")


def code(text: str):
    return nbf.v4.new_code_cell(textwrap.dedent(text).strip() + "\n")


def build_notebook():
    nb = nbf.v4.new_notebook()
    nb.metadata["kernelspec"] = {
        "display_name": "Python 3",
        "language": "python",
        "name": "python3",
    }
    nb.metadata["language_info"] = {"name": "python", "version": "3.11"}

    cells = [
        md(
            """
            # US Macro Walkthrough

            This notebook is a Fed Challenge style walkthrough of the US macro picture over roughly the last 12 months, with enough history to show context. It is built to be read end-to-end: each section has a short takeaway box, charts, a compact data table, a policy-transmission discussion, and source links.

            ## How to interpret it

            - The charts show context, generally over the last five years.
            - The tables force a short-horizon discipline: latest, 3 months ago, 12 months ago, and changes over those horizons.
            - The written discussion stays grounded in the data shown directly above it.
            - If a requested series is fragile or unavailable from a stable public endpoint, the notebook says so explicitly instead of filling gaps with guesses.
            """
        ),
        code(
            r'''
            import io
            import textwrap

            import matplotlib.dates as mdates
            import matplotlib.pyplot as plt
            import numpy as np
            import pandas as pd
            import requests
            import seaborn as sns
            from IPython.display import Markdown, display

            plt.style.use("seaborn-v0_8-whitegrid")
            sns.set_palette("deep")
            pd.options.display.float_format = lambda x: f"{x:,.2f}"

            FRED_CSV = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
            FRED_PAGE = "https://fred.stlouisfed.org/series/{series_id}"
            TODAY = pd.Timestamp.today().normalize()
            START = TODAY - pd.DateOffset(years=5)
            SHADE_START = TODAY - pd.DateOffset(months=12)

            session = requests.Session()
            session.headers.update({"User-Agent": "macro-walkthrough/1.0"})
            section_cache = {}


            def fetch_fred(series_id):
                resp = session.get(FRED_CSV.format(series_id=series_id), timeout=30)
                resp.raise_for_status()
                df = pd.read_csv(io.StringIO(resp.text))
                if df.empty or df.columns[-1] != series_id:
                    raise ValueError(f"Unexpected payload for {series_id}")
                df["observation_date"] = pd.to_datetime(df["observation_date"])
                df[series_id] = pd.to_numeric(df[series_id], errors="coerce")
                s = df.set_index("observation_date")[series_id].dropna().sort_index()
                s.name = series_id
                return s


            def fetch_acm_term_premium():
                urls = [
                    "https://www.newyorkfed.org/medialibrary/media/research/data_indicators/ACMTermPremium.xlsx",
                    "https://www.newyorkfed.org/medialibrary/media/research/data_indicators/ACMTermPremia.xlsx",
                    "https://www.newyorkfed.org/medialibrary/media/research/data_indicators/ACMTermPremium.xls",
                    "https://www.newyorkfed.org/medialibrary/media/research/data_indicators/ACMTermPremia.xls",
                ]
                for url in urls:
                    try:
                        resp = session.get(url, timeout=30)
                        if resp.status_code != 200 or len(resp.content) < 5000:
                            continue
                        raw = pd.read_excel(io.BytesIO(resp.content))
                        raw.columns = [str(c).strip() for c in raw.columns]
                        date_col = next((c for c in raw.columns if "date" in c.lower()), raw.columns[0])
                        value_col = next((c for c in raw.columns if "10" in c.lower() and ("tp" in c.lower() or "term" in c.lower())), None)
                        if value_col is None:
                            value_col = next((c for c in raw.columns if "10" in str(c)), None)
                        if value_col is None:
                            continue
                        out = raw[[date_col, value_col]].copy()
                        out[date_col] = pd.to_datetime(out[date_col], errors="coerce")
                        out[value_col] = pd.to_numeric(out[value_col], errors="coerce")
                        out = out.dropna()
                        if out.empty:
                            continue
                        s = out.set_index(date_col)[value_col].sort_index()
                        s.name = "ACMTP10"
                        return s, url
                    except Exception:
                        continue
                return None, None


            def yoy(series, periods):
                return ((series / series.shift(periods)) - 1).mul(100).dropna()


            def qoq_saar(series):
                return (((series / series.shift(1)) ** 4) - 1).mul(100).dropna()


            def spread(a, b):
                df = pd.concat([a, b], axis=1).dropna()
                return df.iloc[:, 0] - df.iloc[:, 1]


            def last_before(series, date):
                x = series.loc[:date].dropna()
                return np.nan if x.empty else x.iloc[-1]


            def fmt(v, units):
                if pd.isna(v):
                    return "n/a"
                if units in {"%", "annualized_%"}:
                    return f"{v:.2f}%"
                if units == "pp":
                    return f"{v:.2f} pp"
                if units == "ratio":
                    return f"{v:.2f}x"
                if units == "thousand":
                    return f"{v:,.0f}k"
                if units == "index":
                    return f"{v:.2f}"
                if units == "bil_usd":
                    return f"${v:,.0f}bn"
                if units == "tril_usd":
                    return f"${v:.2f}tn"
                return f"{v:,.2f}"


            def summary_row(label, series, units, freq):
                latest_date = series.dropna().index.max()
                latest = series.loc[latest_date]
                m3 = last_before(series, latest_date - pd.DateOffset(months=3))
                m12 = last_before(series, latest_date - pd.DateOffset(months=12))
                d3 = latest - m3 if pd.notna(m3) else np.nan
                d12 = latest - m12 if pd.notna(m12) else np.nan
                delta_units = "pp" if units in {"%", "annualized_%"} else units
                return {
                    "Indicator": label,
                    "Latest": fmt(latest, units),
                    "3M Ago": fmt(m3, units),
                    "12M Ago": fmt(m12, units),
                    "Change vs 3M": fmt(d3, delta_units),
                    "Change vs 12M": fmt(d12, delta_units),
                    "Units": units,
                    "Frequency": freq,
                    "_latest": latest,
                }


            def summary_table(rows):
                cols = ["Indicator", "Latest", "3M Ago", "12M Ago", "Change vs 3M", "Change vs 12M", "Units", "Frequency"]
                return pd.DataFrame(rows)[cols]


            def takeaways(items):
                display(Markdown("### Key Takeaways\n" + "\n".join(f"- {x}" for x in items)))


            def sources(items):
                display(Markdown("**Sources**\n" + "\n".join(f"- {label}: {url}" for label, url in items)))


            def fred_source(series_id, label):
                return (label, FRED_PAGE.format(series_id=series_id))


            def stylize(ax, title, ylabel=""):
                ax.set_title(title, loc="left", fontsize=13, weight="bold")
                ax.set_ylabel(ylabel)
                ax.spines["top"].set_visible(False)
                ax.spines["right"].set_visible(False)
                ax.xaxis.set_major_locator(mdates.YearLocator())
                ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
                ax.axvspan(SHADE_START, TODAY, color="#f4d35e", alpha=0.15, lw=0)
            '''
        ),
        md(
            """
            ## Inflation and Inflation Expectations

            The inflation question is not just whether inflation is lower than it was a year ago. It is whether the remaining inflation is broad-based, whether shelter is still distorting the picture, whether expectations remain anchored, and whether wage growth is consistent with a durable return to 2 percent inflation.
            """
        ),
        code(
            r'''
            cpi = fetch_fred("CPIAUCSL")
            core_cpi = fetch_fred("CPILFESL")
            pce = fetch_fred("PCEPI")
            core_pce = fetch_fred("PCEPILFE")
            shelter = fetch_fred("CUSR0000SEHC")
            breakeven5 = fetch_fred("T5YIE")
            forward5y5y = fetch_fred("T5YIFR")
            ahe = fetch_fred("CES0500000003")
            eci = fetch_fred("CIU2010000000000I")

            cpi_yoy = yoy(cpi, 12)
            core_cpi_yoy = yoy(core_cpi, 12)
            pce_yoy = yoy(pce, 12)
            core_pce_yoy = yoy(core_pce, 12)
            shelter_yoy = yoy(shelter, 12)
            ahe_yoy = yoy(ahe, 12)
            eci_yoy = yoy(eci, 4)

            rows = [
                summary_row("CPI headline YoY", cpi_yoy, "%", "Monthly"),
                summary_row("CPI core YoY", core_cpi_yoy, "%", "Monthly"),
                summary_row("PCE headline YoY", pce_yoy, "%", "Monthly"),
                summary_row("PCE core YoY", core_pce_yoy, "%", "Monthly"),
                summary_row("Shelter CPI YoY", shelter_yoy, "%", "Monthly"),
                summary_row("5Y breakeven", breakeven5, "%", "Daily"),
                summary_row("5Y5Y forward inflation", forward5y5y, "%", "Daily"),
                summary_row("Average hourly earnings YoY", ahe_yoy, "%", "Monthly"),
                summary_row("Employment cost index YoY", eci_yoy, "%", "Quarterly"),
            ]
            display(summary_table(rows))

            fig, axes = plt.subplots(2, 2, figsize=(15, 10))
            cpi_yoy.loc[START:].plot(ax=axes[0, 0], label="CPI headline")
            core_cpi_yoy.loc[START:].plot(ax=axes[0, 0], label="CPI core")
            pce_yoy.loc[START:].plot(ax=axes[0, 0], label="PCE headline")
            core_pce_yoy.loc[START:].plot(ax=axes[0, 0], label="PCE core")
            axes[0, 0].axhline(2, color="black", ls="--", lw=1)
            stylize(axes[0, 0], "Inflation YoY", "Percent")
            axes[0, 0].legend(frameon=False, ncol=2)

            shelter_yoy.loc[START:].plot(ax=axes[0, 1], color="#bc5090", label="Shelter CPI")
            axes[0, 1].axhline(2, color="black", ls="--", lw=1)
            stylize(axes[0, 1], "Shelter Inflation Proxy", "Percent")
            axes[0, 1].legend(frameon=False)

            breakeven5.loc[START:].plot(ax=axes[1, 0], label="5Y breakeven")
            forward5y5y.loc[START:].plot(ax=axes[1, 0], label="5Y5Y forward")
            axes[1, 0].axhline(2, color="black", ls="--", lw=1)
            stylize(axes[1, 0], "Inflation Compensation", "Percent")
            axes[1, 0].legend(frameon=False)

            ahe_yoy.loc[START:].plot(ax=axes[1, 1], label="AHE YoY")
            eci_yoy.loc[START:].plot(ax=axes[1, 1], label="ECI YoY")
            stylize(axes[1, 1], "Wage Growth", "Percent")
            axes[1, 1].legend(frameon=False)
            plt.tight_layout()
            plt.show()

            core_pce_now = rows[3]["_latest"]
            shelter_now = rows[4]["_latest"]
            exp_now = rows[6]["_latest"]
            ahe_now = rows[7]["_latest"]
            eci_now = rows[8]["_latest"]

            takeaways([
                f"Core PCE is {core_pce_now:.2f}% YoY, the cleanest single broad inflation gauge in this notebook.",
                f"Shelter CPI is {shelter_now:.2f}% YoY, which matters because shelter tends to lag market rents.",
                f"5Y5Y forward inflation is {exp_now:.2f}%, so market-based long-run inflation compensation can be checked directly.",
                f"Wage growth is still {ahe_now:.2f}% on AHE and {eci_now:.2f}% on ECI, relevant for services inflation persistence.",
            ])

            display(Markdown(textwrap.dedent(f"""
            **Discussion**

            The table and first chart show that inflation has cooled materially from cycle highs, but the policy question is whether the remaining inflation is still too sticky. Core PCE is **{core_pce_now:.2f}%**, while shelter inflation remains **{shelter_now:.2f}%**. That matters because the Fed has to decide how much of the remaining inflation problem is lagging shelter measurement versus genuinely persistent underlying pressure.

            Expectations still matter because inflation is much harder to push back to target if firms and households start to extrapolate recent inflation. The market-based 5Y5Y forward at **{exp_now:.2f}%** is more consistent with anchored expectations than with a de-anchoring story.

            Wage growth remains above a pace that would obviously fit 2 percent inflation unless productivity is strong. That does not prove inflation will re-accelerate, but it does argue for caution before concluding that the inflation problem is finished.
            """)))

            sources([
                fred_source("CPIAUCSL", "CPI headline"),
                fred_source("CPILFESL", "CPI core"),
                fred_source("PCEPI", "PCE headline"),
                fred_source("PCEPILFE", "PCE core"),
                fred_source("CUSR0000SEHC", "Shelter CPI"),
                fred_source("T5YIE", "5Y breakeven"),
                fred_source("T5YIFR", "5Y5Y forward inflation"),
                fred_source("CES0500000003", "Average hourly earnings"),
                fred_source("CIU2010000000000I", "Employment cost index"),
            ])

            section_cache["inflation"] = {
                "core_pce": core_pce_now,
                "shelter": shelter_now,
                "exp": exp_now,
                "ahe": ahe_now,
                "eci": eci_now,
            }
            '''
        ),
        md(
            """
            ## Labor Market and Slack

            The labor market is the bridge between inflation and growth. A soft landing requires labor demand to cool enough to ease wage pressure without producing a sharp increase in layoffs and unemployment.
            """
        ),
        code(
            r'''
            unrate = fetch_fred("UNRATE")
            u6 = fetch_fred("U6RATE")
            prime_epop = fetch_fred("LNS12300060")
            payrolls = fetch_fred("PAYEMS")
            claims = fetch_fred("ICSA")
            unemployed = fetch_fred("UNEMPLOY")
            openings = fetch_fred("JTSJOL")
            quits = fetch_fred("JTSQUR")

            payroll_change = payrolls.diff().dropna()
            payroll_3m = payroll_change.rolling(3).mean().dropna()
            vu = (openings / unemployed).dropna()

            rows = [
                summary_row("Unemployment rate (U-3)", unrate, "%", "Monthly"),
                summary_row("U-6 underemployment", u6, "%", "Monthly"),
                summary_row("Prime-age EPOP", prime_epop, "%", "Monthly"),
                summary_row("Payroll change", payroll_change, "thousand", "Monthly"),
                summary_row("Payroll change, 3M avg", payroll_3m, "thousand", "Monthly"),
                summary_row("Initial claims", claims, "thousand", "Weekly"),
                summary_row("JOLTS openings", openings, "thousand", "Monthly"),
                summary_row("Quits rate", quits, "%", "Monthly"),
                summary_row("Vacancy / unemployment ratio", vu, "ratio", "Monthly"),
            ]
            display(summary_table(rows))

            fig, axes = plt.subplots(2, 2, figsize=(15, 10))
            unrate.loc[START:].plot(ax=axes[0, 0], label="U-3")
            u6.loc[START:].plot(ax=axes[0, 0], label="U-6")
            stylize(axes[0, 0], "Unemployment and Underemployment", "Percent")
            axes[0, 0].legend(frameon=False)

            prime_epop.loc[START:].plot(ax=axes[0, 1], color="#ef5675")
            stylize(axes[0, 1], "Prime-Age Employment-Population Ratio", "Percent")

            payroll_change.loc[START:].plot(ax=axes[1, 0], alpha=0.45, label="Monthly change")
            payroll_3m.loc[START:].plot(ax=axes[1, 0], lw=2.5, label="3M avg")
            axes[1, 0].axhline(0, color="black", ls="--", lw=1)
            stylize(axes[1, 0], "Payroll Growth", "Thousands")
            axes[1, 0].legend(frameon=False)

            claims.loc[START:].plot(ax=axes[1, 1], label="Initial claims")
            openings.loc[START:].plot(ax=axes[1, 1], label="JOLTS openings")
            vu.loc[START:].plot(ax=axes[1, 1], label="V/U ratio")
            stylize(axes[1, 1], "Claims, Openings, and Tightness")
            axes[1, 1].legend(frameon=False)
            plt.tight_layout()
            plt.show()

            u_now = rows[0]["_latest"]
            prime_now = rows[2]["_latest"]
            pay_now = rows[4]["_latest"]
            claims_now = rows[5]["_latest"]
            quits_now = rows[7]["_latest"]
            vu_now = rows[8]["_latest"]

            takeaways([
                f"U-3 unemployment is {u_now:.2f}%, and prime-age EPOP is {prime_now:.2f}%.",
                f"Payroll growth has averaged {pay_now:,.0f}k over the last three months.",
                f"Initial claims are {claims_now:,.0f}k, which helps separate slower hiring from actual layoff stress.",
                f"The quits rate is {quits_now:.2f}% and the vacancy-to-unemployment ratio is {vu_now:.2f}x.",
            ])

            display(Markdown(textwrap.dedent(f"""
            **Discussion**

            The labor market has cooled more through weaker hiring and fewer openings than through a large layoff cycle. That is why it helps to look at payroll momentum, claims, openings, and the vacancy-to-unemployment ratio together rather than relying on one series.

            The current combination of unemployment at **{u_now:.2f}%**, prime-age EPOP at **{prime_now:.2f}%**, and a 3-month payroll average of **{pay_now:,.0f}k** still looks more like moderation than outright labor-market damage. That is supportive of the soft-landing narrative.

            The risk for policy is that labor slack can turn quickly once layoffs start rising in earnest. The clearest signs that would shift the assessment would be a sustained rise in claims, a sharper drop in payroll growth, or a faster increase in unemployment than can be explained by stronger labor supply.
            """)))

            sources([
                fred_source("UNRATE", "U-3 unemployment"),
                fred_source("U6RATE", "U-6"),
                fred_source("LNS12300060", "Prime-age EPOP"),
                fred_source("PAYEMS", "Payroll employment"),
                fred_source("ICSA", "Initial claims"),
                fred_source("UNEMPLOY", "Number unemployed"),
                fred_source("JTSJOL", "JOLTS openings"),
                fred_source("JTSQUR", "JOLTS quits rate"),
            ])

            section_cache["labor"] = {
                "unrate": u_now,
                "prime_epop": prime_now,
                "payroll_3m": pay_now,
                "claims": claims_now,
                "vu": vu_now,
            }
            '''
        ),
        md(
            """
            ## Growth and Demand

            Monetary policy works with lags, so growth data help answer whether restrictive rates are merely cooling demand to trend or are pushing the economy toward a more material slowdown.
            """
        ),
        code(
            r'''
            gdp = fetch_fred("GDPC1")
            real_pce = fetch_fred("PCEC96")
            indpro = fetch_fred("INDPRO")
            real_retail = fetch_fred("RRSFS")

            try:
                core_demand = fetch_fred("W875RX1")
                core_label = "Real final sales to private domestic purchasers"
                core_yoy = yoy(core_demand, 4)
                core_freq = "Quarterly"
                core_source = fred_source("W875RX1", core_label)
            except Exception:
                core_demand = real_retail
                core_label = "Real retail sales proxy"
                core_yoy = yoy(core_demand, 12)
                core_freq = "Monthly"
                core_source = fred_source("RRSFS", core_label)

            gdp_qoq = qoq_saar(gdp)
            gdp_yoy = yoy(gdp, 4)
            pce_yoy = yoy(real_pce, 12)
            indpro_yoy = yoy(indpro, 12)

            rows = [
                summary_row("Real GDP QoQ saar", gdp_qoq, "annualized_%", "Quarterly"),
                summary_row("Real GDP YoY", gdp_yoy, "%", "Quarterly"),
                summary_row("Real PCE YoY", pce_yoy, "%", "Monthly"),
                summary_row("Industrial production YoY", indpro_yoy, "%", "Monthly"),
                summary_row(f"{core_label} YoY", core_yoy, "%", core_freq),
            ]
            display(summary_table(rows))

            fig, axes = plt.subplots(2, 2, figsize=(15, 10))
            gdp_qoq.loc[START:].plot(ax=axes[0, 0], label="QoQ saar")
            gdp_yoy.loc[START:].plot(ax=axes[0, 0], label="YoY")
            axes[0, 0].axhline(0, color="black", ls="--", lw=1)
            stylize(axes[0, 0], "Real GDP Growth", "Percent")
            axes[0, 0].legend(frameon=False)

            pce_yoy.loc[START:].plot(ax=axes[0, 1], label="Real PCE YoY")
            core_yoy.loc[START:].plot(ax=axes[0, 1], label=core_label)
            axes[0, 1].axhline(0, color="black", ls="--", lw=1)
            stylize(axes[0, 1], "Consumer and Core Demand Proxies", "Percent")
            axes[0, 1].legend(frameon=False)

            indpro_yoy.loc[START:].plot(ax=axes[1, 0], color="#374c80")
            axes[1, 0].axhline(0, color="black", ls="--", lw=1)
            stylize(axes[1, 0], "Industrial Production YoY", "Percent")

            gdp.loc[START:].plot(ax=axes[1, 1], label="Real GDP level")
            real_pce.loc[START:].plot(ax=axes[1, 1], label="Real PCE level")
            stylize(axes[1, 1], "Real Activity Levels", "Chained 2017 dollars")
            axes[1, 1].legend(frameon=False)
            plt.tight_layout()
            plt.show()

            gdp_now = rows[0]["_latest"]
            pce_now = rows[2]["_latest"]
            ind_now = rows[3]["_latest"]
            core_now = rows[4]["_latest"]

            takeaways([
                f"Real GDP is running at {gdp_now:.2f}% qoq saar.",
                f"Real PCE growth is {pce_now:.2f}% YoY, which matters because household demand drives most of the cycle.",
                f"Industrial production is {ind_now:.2f}% YoY.",
                f"{core_label} is {core_now:.2f}% YoY.",
            ])

            display(Markdown(textwrap.dedent(f"""
            **Discussion**

            Headline GDP can overstate or understate underlying momentum because inventories and net exports are volatile. That is why the demand panel pairs real PCE with a core-demand proxy. If consumer demand and core domestic demand remain firm, restrictive policy may need to stay in place longer to finish the disinflation job.

            In the current data, GDP at **{gdp_now:.2f}% qoq saar** does not look recessionary on its face. Real PCE at **{pce_now:.2f}% YoY** and industrial production at **{ind_now:.2f}% YoY** help show whether the slowdown is broadening beyond a few interest-sensitive pockets.

            ISM manufacturing PMI was requested, but it is not pulled automatically here because the stable free public programmatic path is not reliable enough for a reproducible notebook. If you want that added manually, the cleanest approach is to point the notebook at a preferred source or local file.
            """)))

            sources([
                fred_source("GDPC1", "Real GDP"),
                fred_source("PCEC96", "Real PCE"),
                fred_source("INDPRO", "Industrial production"),
                core_source,
            ])

            section_cache["growth"] = {
                "gdp_qoq": gdp_now,
                "real_pce": pce_now,
                "indpro": ind_now,
                "core_demand": core_now,
            }
            '''
        ),
        md(
            """
            ## Financial Conditions and Yields

            This section follows the market channel of monetary policy transmission: short rates, the curve, credit spreads, volatility, and broader financial conditions. The point is to see whether markets are reinforcing the policy stance or offsetting it.
            """
        ),
        code(
            r'''
            y3m = fetch_fred("DGS3MO")
            y2 = fetch_fred("DGS2")
            y10 = fetch_fred("DGS10")
            y30 = fetch_fred("DGS30")
            ig = fetch_fred("BAMLC0A0CM")
            hy = fetch_fred("BAMLH0A0HYM2")
            nfci = fetch_fred("NFCI")
            vix = fetch_fred("VIXCLS")
            s10_2 = spread(y10, y2)
            s10_3m = spread(y10, y3m)
            acm, acm_url = fetch_acm_term_premium()

            rows = [
                summary_row("3M Treasury", y3m, "%", "Daily"),
                summary_row("2Y Treasury", y2, "%", "Daily"),
                summary_row("10Y Treasury", y10, "%", "Daily"),
                summary_row("30Y Treasury", y30, "%", "Daily"),
                summary_row("10Y - 2Y curve", s10_2, "%", "Daily"),
                summary_row("10Y - 3M curve", s10_3m, "%", "Daily"),
                summary_row("IG OAS", ig, "%", "Daily"),
                summary_row("HY OAS", hy, "%", "Daily"),
                summary_row("NFCI", nfci, "index", "Weekly"),
                summary_row("VIX", vix, "index", "Daily"),
            ]
            if acm is not None:
                rows.append(summary_row("ACM 10Y term premium", acm, "%", "Daily"))
            display(summary_table(rows))

            fig, axes = plt.subplots(2, 2, figsize=(15, 10))
            y3m.loc[START:].plot(ax=axes[0, 0], label="3M")
            y2.loc[START:].plot(ax=axes[0, 0], label="2Y")
            y10.loc[START:].plot(ax=axes[0, 0], label="10Y")
            y30.loc[START:].plot(ax=axes[0, 0], label="30Y")
            stylize(axes[0, 0], "Treasury Yields", "Percent")
            axes[0, 0].legend(frameon=False, ncol=2)

            s10_2.loc[START:].plot(ax=axes[0, 1], label="10Y-2Y")
            s10_3m.loc[START:].plot(ax=axes[0, 1], label="10Y-3M")
            axes[0, 1].axhline(0, color="black", ls="--", lw=1)
            stylize(axes[0, 1], "Curve Slopes", "Percent")
            axes[0, 1].legend(frameon=False)

            ig.loc[START:].plot(ax=axes[1, 0], label="IG OAS")
            hy.loc[START:].plot(ax=axes[1, 0], label="HY OAS")
            stylize(axes[1, 0], "Credit Spreads", "Percent")
            axes[1, 0].legend(frameon=False)

            nfci.loc[START:].plot(ax=axes[1, 1], label="NFCI")
            vix.loc[START:].plot(ax=axes[1, 1], label="VIX")
            if acm is not None:
                acm.loc[START:].plot(ax=axes[1, 1], label="ACM term premium")
            stylize(axes[1, 1], "Broader Financial Conditions")
            axes[1, 1].legend(frameon=False)
            plt.tight_layout()
            plt.show()

            y10_now = rows[2]["_latest"]
            curve_now = rows[4]["_latest"]
            curve3m_now = rows[5]["_latest"]
            ig_now = rows[6]["_latest"]
            hy_now = rows[7]["_latest"]
            nfci_now = rows[8]["_latest"]
            vix_now = rows[9]["_latest"]

            items = [
                f"The 10Y Treasury yield is {y10_now:.2f}%, while the 10Y-2Y and 10Y-3M slopes are {curve_now:.2f} pp and {curve3m_now:.2f} pp.",
                f"IG and HY spreads are {ig_now:.2f}% and {hy_now:.2f}%, respectively.",
                f"NFCI is {nfci_now:.2f} and VIX is {vix_now:.2f}.",
            ]
            if acm is not None:
                items.append(f"The ACM 10Y term premium loaded successfully and is {rows[10]['_latest']:.2f}%.")
            else:
                items.append("The ACM 10Y term premium did not load from the public NY Fed file path in this run, so no value is asserted.")
            takeaways(items)

            display(Markdown(textwrap.dedent(f"""
            **Discussion**

            Markets are one of the main channels through which monetary policy affects the economy. Even if the policy rate is restrictive, private financial conditions can ease if long yields fall, credit spreads remain tight, or risk appetite improves.

            In the current data, HY OAS is **{hy_now:.2f}%** and NFCI is **{nfci_now:.2f}**. If those remain benign, markets may be cushioning the real economy against some of the intended restraint. If spreads widen sharply or the curve steepens for bad reasons, the downside growth risk rises much faster.

            The curve also matters because it encodes both expected short rates and term premium. That is why the ACM term premium is useful when available: it helps separate long-rate moves driven by policy expectations from moves driven by compensation for duration risk.
            """)))

            src = [
                fred_source("DGS3MO", "3M Treasury"),
                fred_source("DGS2", "2Y Treasury"),
                fred_source("DGS10", "10Y Treasury"),
                fred_source("DGS30", "30Y Treasury"),
                fred_source("BAMLC0A0CM", "IG OAS"),
                fred_source("BAMLH0A0HYM2", "HY OAS"),
                fred_source("NFCI", "NFCI"),
                fred_source("VIXCLS", "VIX"),
            ]
            if acm_url:
                src.append(("New York Fed ACM term premium", acm_url))
            sources(src)

            section_cache["financial"] = {
                "hy": hy_now,
                "nfci": nfci_now,
                "curve": curve_now,
            }
            '''
        ),
        md(
            """
            ## Balance Sheet and Liquidity

            The policy rate is not the whole stance. QT, reserve balances, and ON RRP usage shape the plumbing of money markets and determine how close the system may be getting to reserve scarcity.
            """
        ),
        code(
            r'''
            walcl = fetch_fred("WALCL") / 1000.0
            reserves = fetch_fred("WRESBAL")
            onrrp = fetch_fred("RRPTTLD")

            rows = [
                summary_row("Fed total assets", walcl, "tril_usd", "Weekly"),
                summary_row("Reserve balances", reserves, "bil_usd", "Weekly"),
                summary_row("ON RRP usage", onrrp, "bil_usd", "Daily"),
            ]
            display(summary_table(rows))

            fig, axes = plt.subplots(1, 2, figsize=(15, 5))
            walcl.loc[START:].plot(ax=axes[0], label="Fed total assets")
            reserves.loc[START:].plot(ax=axes[0], label="Reserve balances")
            stylize(axes[0], "Balance Sheet and Reserves")
            axes[0].legend(frameon=False)

            onrrp.loc[START:].plot(ax=axes[1], label="ON RRP usage", color="#ff764a")
            stylize(axes[1], "ON RRP Usage", "Billions of dollars")
            axes[1].legend(frameon=False)
            plt.tight_layout()
            plt.show()

            assets_now = rows[0]["_latest"]
            reserves_now = rows[1]["_latest"]
            onrrp_now = rows[2]["_latest"]

            takeaways([
                f"Fed total assets are about ${assets_now:.2f}tn.",
                f"Reserve balances are about ${reserves_now:,.0f}bn.",
                f"ON RRP usage is about ${onrrp_now:,.0f}bn.",
            ])

            display(Markdown(textwrap.dedent(f"""
            **Discussion**

            QT does not transmit to the real economy in the same way as a rate hike, but it matters for liquidity conditions and money-market plumbing. The key question is where runoff is being absorbed.

            If ON RRP balances fall while reserves remain comfortable, QT can continue with relatively limited stress. If reserve balances fall toward a level banks view as scarce, funding volatility can appear quickly. That is why the combination of Fed assets, reserve balances, and ON RRP usage belongs in a Fed Challenge policy notebook.

            The current readings of roughly **${assets_now:.2f}tn** in assets, **${reserves_now:,.0f}bn** in reserves, and **${onrrp_now:,.0f}bn** in ON RRP help frame whether balance-sheet normalization still looks smooth or is getting closer to the point where runoff could need adjustment.
            """)))

            sources([
                fred_source("WALCL", "Fed total assets"),
                fred_source("WRESBAL", "Reserve balances"),
                fred_source("RRPTTLD", "ON RRP usage"),
            ])

            section_cache["liquidity"] = {
                "reserves": reserves_now,
                "onrrp": onrrp_now,
            }
            '''
        ),
        md(
            """
            ## So What Does This Imply for Policy?

            A strong Fed Challenge answer does not just summarize the charts. It weighs the policy tradeoff across inflation, labor, growth, financial conditions, and market plumbing.
            """
        ),
        code(
            r'''
            infl = section_cache["inflation"]
            labor = section_cache["labor"]
            growth = section_cache["growth"]
            fin = section_cache["financial"]
            liq = section_cache["liquidity"]

            items = []
            items.append(
                f"Core PCE is {infl['core_pce']:.2f}%, which still argues for caution unless disinflation continues."
                if infl["core_pce"] > 2.5
                else f"Core PCE is {infl['core_pce']:.2f}%, so inflation is close enough to target that activity risks deserve equal weight."
            )
            items.append(f"Unemployment at {labor['unrate']:.2f}% and V/U at {labor['vu']:.2f}x suggest labor is cooler but not obviously weak.")
            items.append(f"GDP at {growth['gdp_qoq']:.2f}% qoq saar and real PCE at {growth['real_pce']:.2f}% YoY suggest the economy is slowing, not collapsing.")
            items.append(f"HY OAS at {fin['hy']:.2f}% and NFCI at {fin['nfci']:.2f} show whether markets are reinforcing or offsetting restraint.")
            items.append(
                "QT can be adjusted separately from the policy rate if reserve scarcity becomes a concern."
                if liq["onrrp"] < 200 and liq["reserves"] < 3500
                else "Liquidity data do not rule out continued QT, but reserves and funding conditions still need monitoring."
            )
            takeaways(items)

            display(Markdown(textwrap.dedent(f"""
            **Policy synthesis**

            The broad message from this notebook is a **cautious, data-dependent policy stance**. Inflation has improved, but core PCE is still **{infl['core_pce']:.2f}%** and wage growth is not yet obviously consistent with a comfortable 2 percent inflation environment. That weakens the case for declaring the inflation fight finished.

            At the same time, the labor market and growth data do not yet describe an economy in obvious distress. Unemployment is **{labor['unrate']:.2f}%**, the 3-month payroll average remains positive, and real activity still looks more resilient than recessionary. That weakens the case for aggressive rescue easing.

            The main ambiguity is whether markets are offsetting restraint. If financial conditions remain relatively easy while growth stays positive, policy may need to remain restrictive for longer. If labor, demand, and inflation all soften together, the case for easing becomes much stronger.

            The balance-sheet caveat is separate: the FOMC could choose to adjust QT for market-functioning reasons even if the desired stance of the policy rate has not changed.

            **Bottom line:** the most defensible baseline is gradualism. Faster cuts would need clearer evidence of softer labor and demand or cleaner progress on core inflation. Renewed tightening would need evidence that disinflation has stalled and that financial conditions have eased enough to re-ignite demand.
            """)))
            '''
        ),
    ]

    nb.cells = cells
    return nb


def main():
    nb = build_notebook()
    with NOTEBOOK_PATH.open("w", encoding="utf-8") as f:
        nbf.write(nb, f)

    with NOTEBOOK_PATH.open("r", encoding="utf-8") as f:
        nb = nbf.read(f, as_version=4)

    NotebookClient(nb, timeout=300, kernel_name="python3", allow_errors=False).execute()

    with NOTEBOOK_PATH.open("w", encoding="utf-8") as f:
        nbf.write(nb, f)


if __name__ == "__main__":
    main()
