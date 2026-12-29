# Which gold loans are underwater?

For every month since January 2024: a gold loan taken that month at the RBI cap then in force, against what the same gold is worth now.

**Page:** https://yashpatil25.github.io/gold-loan-ltv/

Prompted by [Why are banks auctioning gold?](https://zerodhavarsity.substack.com/p/why-are-banks-auctioning-gold) (Zerodha Varsity).

## Run it

```
pip install -r requirements.txt
python fetch_prices.py    # optional: rebuilds prices.csv and facts.json from the sources
python gold_loans.py      # self-test, then writes docs/index.html
```

## Data

| File | What |
|---|---|
| `prices.csv` | Monthly average, rupees per 10 g of 999 gold, before GST. RBI Handbook Table 164 (Mumbai) to April 2026, scaled from 995 to 999; then the average of IBJA daily rates. |
| `facts.json` | Latest and peak daily rate, the 30-day average before the peak, and daily volatility, all from IBJA. |

IBJA shows only about 80 days at a time, so older days come from Internet Archive copies of the same page.

Assumptions and limits are on the page. The price simulation comes from [Maze](https://github.com/Yashpatil25/Maze). Illustrative research, not financial advice.
