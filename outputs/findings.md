# Findings: Bramble & Co. store profit and retention (simulated data)

All numbers are produced by `python/03_analysis.py` from `data/clean/`. Years are calendar years; 2025 is the focus.

## 1. Selling more, earning less per dollar
- Net revenue grew **49%** in 2025 ($1,642K -> $2,443K), but profit after marketing grew only **2%** ($403K -> $411K).
- Profit after marketing fell from **24.6%** to **16.8%** of revenue, because ad spend grew **90%** ($406K -> $771K). Contribution margin held steady at 49.3% -> 48.4% of revenue, so the problem is marketing efficiency, not product margins.
- Blended paid CAC rose from **$32.07** to **$38.01**.

## 2. Cost to win a customer (CAC)
| Channel | CAC 2024 | CAC 2025 | Change | New customers 2025 |
|---|---|---|---|---|
| Meta Ads | $32.67 | $39.72 | +22% | 8,051 |
| Google Ads | $38.11 | $40.64 | +7% | 2,724 |
| TikTok Ads | $22.14 | $35.82 | +62% | 9,515 |

TikTok spend went from $49K (2024 test) to $341K in 2025 and its CAC rose 62%.

## 3. Who comes back (2024 customers, observed for 12+ months)
Month-1 retention fell from **8.7%** for 2024 cohorts to **7.0%** for Jan-Nov 2025 cohorts, mostly because a much larger share of 2025 customers came from TikTok (14% of new customers in 2024 vs 40% in 2025).

| Channel | Month 1 | Month 3 | Month 6 | Month 12 | Repeat within 12 months |
|---|---|---|---|---|---|
| Meta Ads | 7.4% | 4.9% | 4.2% | 3.1% | 39.7% |
| Google Ads | 11.7% | 8.5% | 6.4% | 5.2% | 57.3% |
| TikTok Ads | 2.7% | 2.1% | 1.7% | 1.0% | 17.7% |
| Email/Organic | 12.6% | 8.9% | 6.8% | 5.5% | 58.2% |

## 4. Does a customer pay back what it cost? (LTV = contribution margin per customer)
| Channel | Cohort | CAC | LTV 3m | LTV 6m | LTV 12m | LTV12 : CAC | Payback |
|---|---|---|---|---|---|---|---|
| Meta Ads | 2024 | $32.67 | $29.82 | $34.44 | $41.19 | 1.26 | 5 months |
| Google Ads | 2024 | $38.11 | $44.06 | $52.28 | $65.04 | 1.71 | 2 months |
| TikTok Ads | 2024 | $22.14 | $12.61 | $14.15 | $16.20 | 0.73 | not within 12 months |
| Meta Ads | 2025 | $39.72 | $30.57 | $34.82 | too early | n/a | 11 months |
| Google Ads | 2025 | $40.64 | $43.18 | $51.97 | too early | n/a | 3 months |
| TikTok Ads | 2025 | $35.82 | $11.98 | $13.25 | too early | n/a | not within 12 months |

- LTV 3m / 6m / 12m = contribution margin per customer in their first 3 / 6 / 12 months. Payback = months until that margin covers the CAC (the first-order month counts as month 1). 2025 customers have not had 12 months yet, so their payback is an early read from the oldest 2025 customers.
- **Google Ads** is the best paid channel: a 2025 customer costs $40.64 and pays it back within 3 months.
- **Meta Ads** paid back within 5 months for 2024 customers; at the 2025 CAC it takes 11 months.
- **TikTok Ads** does not pay back within 12 months: 2024 customers earned $16.20 each in their first year against a $22.14 CAC, and 2025 customers cost $35.82.
- **Profit after marketing by channel in 2025:** Meta Ads $139K, Google Ads $168K, TikTok Ads -$207K, Email/Organic $310K (contribution margin from each channel's customers of all years, minus that channel's 2025 spend).

## 5. First-order discount codes
- Across all channels, customers who joined with **WELCOME30** reordered within 12 months **22.4%** of the time, against **51.7%** with no code. Part of that gap is channel mix (most WELCOME30 customers come from TikTok), so compare within one channel:
- **Within Meta Ads:** WELCOME30 customers reordered 28.5% vs 40.4% for WELCOME15, and earned $26.58 vs $40.50 of contribution margin in their first 12 months.
- 1,171 Meta customers joined with WELCOME30 in 2025. If they had behaved like WELCOME15 customers, they would have earned about **$16K** more in their first year (estimate; it assumes the same customers would still have converted at 15% off).

## What to do
1. **Cut TikTok back to a test budget** and only scale it again when a cohort shows LTV above CAC. Keeping TikTok at its 2024 budget in 2025 would have changed profit from new TikTok customers in 2025 from -$216K to -$20K, about **$196K** better (estimate: 2024 CAC, 2025 first-year margin per customer).
2. **Set a CAC ceiling per channel from LTV**: for example, pay no more than the 6-month LTV (Meta 2024 customers: $34.44). Meta's 2025 CAC ($39.72) is above that, so new Meta creative or audiences are needed before adding budget.
3. **Move budget toward Google Ads**, which pays back fastest; test whether more spend keeps its CAC near $41.
4. **Replace WELCOME30 with WELCOME15 or free shipping** in paid campaigns, and test the effect on conversion before rolling it out.
5. **Track profit after marketing monthly**, not revenue, and review cohort LTV against CAC every quarter.
