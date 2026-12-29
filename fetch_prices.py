"""Rebuild prices.csv and facts.json from public pages: RBI monthly averages, then IBJA daily closing rates.
All prices are rupees per 10 grams of 999 gold, before GST."""
import html, json, re, time, urllib.request
import numpy as np, pandas as pd

RBI = "https://rbi.org.in/Scripts/PublicationsView.aspx?id=23989"   # Handbook of Statistics, Table 164
IBJA = "https://ibjarates.com/"                                      # page embeds about 80 days of rates
SNAPSHOTS = ["20260207221234", "20260302080547", "20260711065148", "20260905142355"]  # Oct 2025 to Sep 2026
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def get(url):
    if "web.archive.org" in url:
        time.sleep(10)   # the archive answers 429 to quick repeat requests
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return urllib.request.urlopen(req, timeout=90).read().decode("utf-8", "replace")


def parse_rbi(page):
    """Mumbai gold, monthly average. RBI quotes standard gold (995), so scale to 999."""
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page)))
    out, year = {}, None
    for fy, mon, price in re.findall(r"\b(20\d\d)-\d\d(?= Apr)|\b(" + "|".join(MONTHS) + r") (\d{5,6}\.\d\d)", text):
        if fy:
            year = int(fy)
        elif year:
            m = MONTHS.index(mon) + 1
            out[pd.Period(year=year + (m < 4), month=m, freq="M")] = float(price) * 999 / 995
    return pd.Series(out)


def parse_ibja(page):
    d = json.loads(html.unescape(re.search(r'id="HdnGold" value="([^"]+)"', page)[1]))
    return pd.Series(d["purity999"], pd.to_datetime(d["labels"], format="%d/%m/%Y"), dtype=float)


def main():
    rbi = parse_rbi(get(RBI))
    pages = [f"https://web.archive.org/web/{s}id_/{IBJA}" for s in SNAPSHOTS] + [IBJA]
    daily = pd.concat([parse_ibja(get(u)) for u in pages])
    assert (daily.groupby(level=0).nunique() == 1).all(), "archived copies disagree on a day's rate"
    daily = daily[~daily.index.duplicated()].sort_index()

    ibja = daily.groupby(daily.index.to_period("M")).mean()
    gap = ibja["2026-01"] / rbi["2026-01"] - 1
    assert abs(gap).max() < 0.001, f"RBI and IBJA disagree in the overlap month: {gap}"
    monthly = pd.concat([rbi["2024-01":], ibja[ibja.index > rbi.index[-1]]])
    assert (monthly.index == pd.period_range("2024-01", monthly.index[-1], freq="M")).all(), "missing month"
    pd.DataFrame({"inr_10g_999": monthly.round(0).astype(int),
                  "source": np.where(monthly.index <= rbi.index[-1], "RBI", "IBJA")}).to_csv("prices.csv", index_label="month")

    peak = daily.idxmax()
    ret = np.log(daily).diff()[daily.index.to_series().diff().dt.days <= 5].iloc[-250:]   # skip holes in the archive
    json.dump({"latest_date": f"{daily.index[-1]:%Y-%m-%d}", "latest": daily.iloc[-1],
               "peak_date": f"{peak:%Y-%m-%d}", "peak": daily[peak],
               "avg30_at_peak": round(daily[peak - pd.Timedelta(days=30):peak - pd.Timedelta(days=1)].mean()),
               "dec1": daily["2026-12-01"], "sigma_daily": round(ret.std(), 5), "sigma_days": len(ret)},
              open("facts.json", "w"), indent=1)


if __name__ == "__main__":
    main()
