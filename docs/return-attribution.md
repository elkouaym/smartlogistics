# Return attribution: is it the courier or his parcels?

## Question

A courier shows a 27 % return rate against 17 % for the rest of the fleet. Is he delivering worse, or does he simply receive harder parcels — a seller whose orders are rarely confirmed, a district where customers often refuse?

## Method

Only **finalised** parcels of the period are used (delivered or returned). For courier *c*:

1. **Raw gap.** Return rate of *c* versus all other couriers in scope, with a two-proportion z-test.
2. **Mix-adjusted expectation (indirect standardisation).** For each parcel of *c*, take the return rate that *other* couriers obtain on comparable parcels, with a fallback when the benchmark is thin (fewer than 30 parcels):
   `same district and same seller` → `same district` → `same seller` → `whole fleet`.
   Broader levels are computed on the parcels *not already used* by a finer benchmark, so that a high-risk seller matched on its own does not inflate the district rate applied to the courier's other parcels.
   The sum of these probabilities is the **expected** number of returns *E*.
3. **Standardised return ratio** `SRR = observed / expected`. SRR ≈ 1: the gap is explained by the mix. SRR > 1: the courier has more returns than colleagues on the same kind of parcels.
4. **Significance.** The z-score `(observed − E) / √variance` gives a two-sided p-value. The variance adds the courier's own outcome variance, Σ p(1 − p), and the sampling uncertainty of each benchmark rate, Σ m² · p(1 − p) / n (m = the courier's parcels in the stratum, n = the benchmark's parcels). Without the second term the test would be over-confident, because each agency only has a handful of couriers to compare with.
5. **Where the returns concentrate.** For each dimension (seller, district, category): the courier's rate per segment with a 95 % Wilson interval, the benchmark of other couriers in the same segment, expected and **excess returns**, and a chi-square test of independence (Cramér's V as effect size) after merging groups with expected counts below 5.

## Verdicts

Rules are applied in this order:

| Code | Meaning |
|---|---|
| `INSUFFICIENT_DATA` | Fewer than 30 finalised parcels for the courier or the rest of the fleet |
| `EXCESS_NOT_EXPLAINED` | Excess persists after adjustment (SRR > 1, p < 0.05). Checked first, so a courier whose easy districts make his raw rate look normal is still flagged |
| `NO_EXCESS` | The courier's raw return rate is not above the fleet's, and no adjusted excess |
| `NOT_SIGNIFICANT` | Higher raw rate, but the raw gap is not significant (p ≥ 0.05) |
| `EXPLAINED_BY_MIX` | Significant raw gap, no significant adjusted excess, and the parcel mix explains at least half of the gap |
| `TO_CONFIRM` | Significant raw gap that the mix does not explain, but the adjusted excess is not significant yet: widen the period before concluding |

On the demo data over 30 days this gives one `EXCESS_NOT_EXPLAINED` (Karim T., ratio 1.86), two `EXPLAINED_BY_MIX` (Hamza B. and Soufiane B.) and one `TO_CONFIRM` (Zakaria M., ratio 1.46, p = 0.07); over 90 days Zakaria M.'s ratio falls to 1.15 and the gap is explained by his portfolio, as the "widen the period" advice suggests.

## Correlation is not causation

The analysis describes **associations**. Districts are not assigned to couriers at random, and unmeasured factors (delivery time slots, address quality, order confirmation by the seller, weather) can produce the same pattern. The interface always shows this warning. To establish a cause, run a controlled rotation of districts between couriers for two to four weeks and compare.

## Demo data

The seeded dataset is synthetic. Two patterns were planted on purpose so that the analysis has something to find; they are documented in `backend/smartlogistics/seed.py`:

- one courier has a genuine excess of returns on every kind of parcel;
- another courier works in two districts with frequent refusals and receives many parcels from a seller with poor order confirmation — his high raw rate is explained by the mix.
