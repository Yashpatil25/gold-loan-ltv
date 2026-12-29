"""What does a gold loan taken in each month since 2024 look like today, at the RBI cap then in force?
Reads prices.csv and facts.json, writes docs/index.html. Illustrative research, not advice."""
import json, sys
import numpy as np, pandas as pd
import plotly.graph_objects as go

NEW_RULES = pd.Period("2026-04", "M")
SIZES = {.75: "above ₹5 lakh", .80: "₹2.5–5 lakh", .85: "up to ₹2.5 lakh"}
COLORS = {.75: "#257de0", .80: "#00b894", .85: "#f47230"}
FALL, HORIZON, N_SIMS = 0.10, 126, 20_000   # further fall; six months of trading days; paths


def simulate_paths(last_price, mu, sigma, horizon, n_sims, rng):
    """From Maze, scenario_engine/monte_carlo.py, with a seeded generator."""
    return last_price * np.exp(np.cumsum(rng.normal(mu, sigma, (n_sims, horizon)), axis=1))


def compute(price, now):
    """Loan at the cap on the month's average price, as a share of what the same gold is worth now."""
    d = pd.DataFrame({cap: cap * price / now for cap in SIZES})
    d.loc[d.index < NEW_RULES, [.80, .85]] = np.nan   # one 75% cap for every size before April 2026
    return d


def breached(price, at, used=1.0):
    """Share of months whose loan is over its cap at price `at`, if borrowers took `used` of the cap."""
    return (price * used > at).mean()


def chart(d):
    x = d.index.to_timestamp()
    fig = go.Figure()
    old = d.index[-1] - 12
    fig.add_vrect(x0=x[0], x1=old.to_timestamp(), fillcolor="#E9EDF0", line_width=0, layer="below")
    fig.add_annotation(x=x[0], y=1.13, xanchor="left", yanchor="top", showarrow=False, align="left",
                       text="Shaded: past the 12-month limit,<br>so normally repaid or renewed", font_color="#5B6878")
    for y, t in [(1, "100%: underwater today"), (1 - FALL, f"{1 - FALL:.0%}: underwater after<br>another {FALL:.0%} fall")]:
        fig.add_hline(y=y, line=dict(color="#5B6878", width=1.5, dash="6px,4px"), layer="below")
        fig.add_annotation(x=x[0], y=y, xanchor="left", yanchor="bottom", showarrow=False, align="left", text=t, font_color="#14213D")
    for cap, size in SIZES.items():
        s = d[cap].dropna()
        fig.add_scatter(x=s.index.to_timestamp(), y=s, name=f"{cap:.0%} cap, {size}", mode="lines+markers",
                        line=dict(color=COLORS[cap], width=2), marker=dict(size=8, line=dict(color="#F5F7F8", width=2)),
                        hovertemplate="%{y:.0%}")
    fig.update_layout(height=460, margin=dict(l=10, r=10, t=10, b=10), hovermode="x unified",
                      font_family="system-ui, sans-serif",   # a web font loads after Plotly measures its labels
                      font_color="#14213D", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      legend=dict(orientation="h", y=-0.15), yaxis=dict(tickformat=".0%", showgrid=False, dtick=.2, tick0=0, range=[.32, 1.14]),
                      xaxis=dict(hoverformat="Loan taken %b %Y", showgrid=False, title="Month the loan was taken"))
    return fig.to_html(full_html=False, include_plotlyjs="cdn", config=dict(displayModeBar=False, responsive=True))


def inr(v):
    n = f"{v:.0f}"   # lakh grouping: 1,24,745
    return "₹" + (n[:-5] + "," if len(n) > 5 else "") + n[-5:-3] + "," + n[-3:]


def names(idx):
    m = [p.strftime('%B') for p in idx]
    return " and ".join([", ".join(m[:-1]), m[-1]] if len(m) > 1 else m)


def render(price, f):
    now, latest, peak_day = f["latest"], pd.Timestamp(f["latest_date"]), pd.Timestamp(f["peak_date"])
    d = compute(price, now)
    top, small, big = d[.85].idxmax(), d[.85].dropna(), d[.75]
    under = small[small > 1]
    worst = big[big.index < NEW_RULES].idxmax()   # later caps already include interest
    assert len(under) and big.max() < 1, "prices moved: the headline and first paragraphs need rewriting"
    be = (1 / big[worst] - 1) / ((latest - worst.to_timestamp() - pd.Timedelta(days=14)).days / 365)   # mid-month start

    end = simulate_paths(now, 0, f["sigma_daily"], HORIZON, N_SIMS, np.random.default_rng(0))[:, -1]
    live = d.index[d.index > latest.to_period("M") + 6 - 12]          # loans still inside 12 months at the horizon
    pick = price[live].idxmax()
    rng = "".join(f"<tr><td>{n}</td><td>{inr(p)}</td><td>{p / now - 1:+.0%}</td>"
                  + "".join(f"<td>{c * price[pick] / p:.0%}</td>" for c in SIZES) + "</tr>"
                  for n, p in zip(["Low (1 in 20 ends below)", "Middle", "High (1 in 20 ends above)"], np.percentile(end, [5, 50, 95])))
    p_under = {c: (c * price[pick] / end > 1).mean() for c in SIZES}

    book = price[(price.index >= "2025-12") & (price.index <= "2026-11")]   # loans under 12 months old on 1 December
    # 5 of 12 months (42%) is the nearest an equal-weight year gets to 40%
    used = next(u for u in np.arange(1, 0, -.01) if breached(book, f["dec1"], u) <= .42)
    rows = "".join(f"<tr><td>{m.strftime('%b %Y')}</td><td>{inr(price[m])}</td>"
                   + "".join("<td>–</td>" if pd.isna(v) else f"<td>{v:.0%}</td>" for v in d.loc[m]) + "</tr>" for m in d.index[::-1])
    caps = "".join(f"<th>{c:.0%} cap</th>" for c in SIZES)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Which gold loans are underwater?</title>
<meta name="description" content="Every month since January 2024: a gold loan taken at the RBI cap, against what the gold is worth now.">
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;600&family=Source+Serif+4:opsz,wght@8..60,600&display=swap" rel="stylesheet">
<style>
:root{{--ink:#14213D;--bg:#F5F7F8;--muted:#5B6878;--line:#D5DBE1;color-scheme:light}}
body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 "IBM Plex Sans",system-ui,sans-serif}}
main{{max-width:880px;margin:auto;padding:40px 20px}}
h1{{font:600 clamp(2rem,6vw,3.4rem)/1.08 "Source Serif 4",Georgia,serif;margin:.2em 0 .4em}}
h2{{font:600 1.35rem "Source Serif 4",Georgia,serif;margin:2.2em 0 .5em}}
p,li{{max-width:68ch}} .muted{{color:var(--muted);font-size:.9rem}} a{{color:inherit}}
table{{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}} td,th{{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line)}}
.wrap{{overflow-x:auto}} summary{{cursor:pointer;font-weight:600}}
</style></head><body><main>
<p class="muted">Gold at {inr(now)} per 10 grams (IBJA 999, {latest:%d %b %Y}).</p>
<h1>Which gold loans are underwater?</h1>
<p><b>At the RBI cap, the small loans.</b> A loan of up to ₹2.5 lakh taken at 85% in {names(under.index)} 2026 will cost more to repay at maturity than its gold is worth today. The worst month is {top.strftime('%B')}, at {small.max():.0%}.</p>
<p>No month's 75% loan is underwater before interest. {worst.strftime('%B %Y')} stands at {big[worst]:.0%}, and simple interest above about {be:.0%} a year is enough to push it over.</p>
<div class="wrap">{chart(d)}</div>
<p class="muted">Loan as a share of what the same gold is worth now, if it was taken at the cap on that month's average price and nothing has been repaid.</p>

<h2>The borrower at the very top</h2>
<p>Gold peaked at {inr(f['peak'])} on {peak_day:%d %B %Y} and has fallen {1 - now / f['peak']:.0%} since. A 75% loan on that day's price would stand at <b>{.75 * f['peak'] / now:.0%}</b> today, before interest: underwater. At a round 30% fall it would be {.75 / .7:.0%}, and an 85% loan {.85 / .7:.0%}.</p>
<p>But lenders may not value gold at a one-day spike. RBI's rules use the 30-day average price, or the previous day's close if that is lower (before April 2026, just the average). The 30-day average going into the peak was {inr(f['avg30_at_peak'])}, so the most that borrower could get at 75% stands at <b>{.75 * f['avg30_at_peak'] / now:.0%}</b> today. That is why the chart uses monthly averages.</p>

<h2>Six months from now</h2>
<p>The range below is for a loan taken in {pick.strftime('%B %Y')}, the highest-priced month whose loans will still be inside 12 months by then.</p>
<div class="wrap"><table><tr><th>Gold price</th><th>Per 10 g</th><th>Change</th>{caps}</tr>{rng}</table></div>
<p>In {p_under[.75]:.0%} of simulated paths the 75% loan ends underwater; for the 85% loan it is {p_under[.85]:.0%}.</p>
<p class="muted">{N_SIMS:,} random paths with no trend, using the last {f['sigma_days']} daily moves ({f['sigma_daily'] * 252 ** .5:.0%} a year). This shows how wide the outcomes are. It does not forecast a direction, and real gold prices jump more than this model allows.</p>

<h2>Check: does this match the 40% figure?</h2>
<p>Not at the cap. The Chamber of Trade and Industry, a trade body, <a href="https://menafn.com/1112085995/Gold-Loan-Crisis-Affects-56-Crore-Families-CTI-Urges-RBI-To-Halt-Auctions-Grant-Six-Month-Relief">estimated on 9 December</a> that about 40% of gold loan accounts had crossed their limit. On 1 December gold was below its average for every one of the previous 12 months, so if everyone had borrowed the maximum, {breached(book, f['dec1']):.0%} would have crossed.</p>
<p>The two agree if the typical borrower took about {used:.0%} of the maximum, which is {.75 * used:.0%} on a 75% cap. So read the chart as the worst case for each month, not the average borrower.</p>

<h2>Method and limits</h2>
<ul>
<li><b>Caps.</b> 75% for every size before April 2026. After that, 85% up to ₹2.5 lakh, 80% up to ₹5 lakh, 75% above (<a href="https://rbi.org.in/Scripts/NotificationUser.aspx?Id=12859">RBI directions</a>). Lenders could switch earlier, so some small loans before April may have been at 85%.</li>
<li><b>Interest.</b> Before April 2026 the chart shows the amount borrowed, so interest comes on top. From April the cap on a bullet loan covers everything due at maturity, so for those loans the chart shows the full amount due, interest included.</li>
<li><b>Prices.</b> RBI's monthly Mumbai average to April 2026, converted from 995 to 999 purity, then the average of IBJA daily rates. The two match within 0.1% in January 2026. These are Indian prices, so they include the import duty changes of July 2024 and May 2026.</li>
<li><b>Falling months.</b> In a month like November 2026 the "previous close" rule would have allowed slightly less than shown.</li>
<li><b>The 40% check</b> gives each of the 12 months equal weight, because lenders do not publish loans by month taken.</li>
</ul>
<details><summary>All months as a table</summary><div class="wrap"><table><tr><th>Loan taken</th><th>Average price, 10 g</th>{caps}</tr>{rows}</table></div></details>
<p class="muted">Prompted by <a href="https://zerodhavarsity.substack.com/p/why-are-banks-auctioning-gold">Why are banks auctioning gold?</a> by Nithin Sasikumar, Zerodha Varsity. Illustrative research by Yash Patil, not financial advice. <a href="https://github.com/Yashpatil25/gold-loan-ltv">Prices and code</a>. <a href="https://yashpatil25.github.io/Portfolio/">Portfolio</a></p>
</main></body></html>"""


def selftest():
    price = pd.Series([100., 100.], pd.PeriodIndex(["2026-03", "2026-04"], freq="M"))
    d = compute(price, 70)   # the article's example: a 30% fall
    assert round(d.loc["2026-03", .75], 2) == 1.07 and round(d.loc["2026-04", .85], 2) == 1.21
    assert pd.isna(d.loc["2026-03", .85]), "85% did not exist before April 2026"
    assert breached(price, 90) == 1 and breached(price, 90, .8) == 0
    assert inr(124745) == "₹1,24,745" and inr(91369) == "₹91,369"
    end = simulate_paths(100, 0, .016, HORIZON, N_SIMS, np.random.default_rng(1))[:, -1]
    exact = 100 * np.exp(-1.645 * .016 * HORIZON ** .5)
    assert abs(np.percentile(end, 5) / exact - 1) < .02, "simulation does not match the exact lognormal range"
    print("selftest ok")


if __name__ == "__main__":
    selftest()
    if "--selftest" not in sys.argv:
        p = pd.read_csv("prices.csv")
        price = pd.Series(p.inr_10g_999.values, pd.PeriodIndex(p.month, freq="M"), dtype=float)
        open("docs/index.html", "w", encoding="utf-8").write(render(price, json.load(open("facts.json"))))
