# Functional analysis

## 1. Business context

In Morocco most e-commerce orders are paid **cash on delivery (COD)**. The customer can refuse the parcel at the door at no cost, so a large share of shipments comes back: Moroccan business press reports return rates of 30–40 % in non-food e-commerce ([Challenge via Le360, Oct. 2026](https://fr.le360.ma/economie/e-commerce-marocain-pourquoi-le-paiement-a-la-livraison-resiste_GI6D4MDOZVBLZNGSR7A5Q67B3M/)) and refusal rates of 20–40 % for merchants ([Le Matin](https://lematin.ma/societe/e-commerce-le-maroc-peut-il-creer-son-propre-paypal/346218/amp)).

For a delivery company working with many sellers, a returned parcel still costs a pickup, one to three delivery attempts, storage and the trip back, but earns only a reduced return fee. Agency managers therefore need to know **where returns come from** (a courier, a seller, a district, a product category) and **what they cost**.

SmartLogistics is a back-office for such a company: a network of agencies, their couriers, the sellers who ship through them, and the parcels in between.

## 2. Problem statement

Agency managers currently see a single return rate per courier. A courier with a high rate gets blamed, even when the cause is the mix of parcels he receives: an unreliable seller, or a district with frequent refusals. Cash collected at the door is reconciled by hand, and claims are followed up in spreadsheets.

**Goal:** give each agency a reliable daily view of delivery performance, decompose return rates into courier, seller, district and category effects, reconcile the cash of each run, and measure profitability per seller and per agency.

## 3. Actors

| Actor | Type | Responsibilities in the system |
|---|---|---|
| Network director (`ADMIN`) | Primary | Sees every agency, compares agencies, manages privacy requests |
| Agency manager (`MANAGER`) | Primary | Steers one agency: KPIs, couriers, sellers, expenses, profitability |
| Dispatcher (`DISPATCHER`) | Primary | Receives parcels, plans runs, closes runs (pointage + cash), handles claims. No access to financial data |
| Courier | Secondary (no account) | Delivers parcels; his outcomes are recorded by the dispatcher at the end of the day |
| Seller | Secondary (external) | Ships parcels; may send a CSV file of new parcels |
| Recipient | Data subject | Receives the parcel; personal data is minimised and can be anonymised |

## 4. Functional requirements

| ID | Requirement |
|---|---|
| FR-01 | Sign in with e-mail and password; role-based access (`ADMIN`, `MANAGER`, `DISPATCHER`) scoped to the user's agency |
| FR-02 | Register a parcel (seller, district, category, recipient, COD amount) with the seller's fees snapshotted |
| FR-03 | Import parcels from a CSV file, validated as a whole before anything is written |
| FR-04 | Check parcels in at the agency (pointage d'arrivée) from a list of tracking codes |
| FR-05 | Search parcels by status, agency, district, seller, courier, category, intake period and text, with sorting and pagination |
| FR-06 | Show a parcel's status timeline, delivery attempts and claims |
| FR-07 | Plan a run: suggested courier per district from sector coverage and current load, vehicle capacity enforced |
| FR-08 | Start a run (parcels go out for delivery, attempt counter increases) |
| FR-09 | Close a run: record every parcel's outcome (pointage) and the cash handed in; compute the expected cash and the gap |
| FR-10 | Manage returns: refusals, three failed attempts, seller cancellations, hand-back to the seller |
| FR-11 | Record and follow claims with a 48-hour response target |
| FR-12 | Record agency expenses by category |
| FR-13 | Dashboard: volume, delivery rate, return rate, open share, average delivery time, first-attempt success, claims per 100 parcels, cost per delivered parcel, margin; trend per day or month |
| FR-14 | Performance tables per courier, seller, agency, district and category, with traffic-light thresholds |
| FR-15 | Return attribution for a courier: compare him with other couriers on the same sellers and districts, test the association, and state whether the gap is explained by his parcel mix |
| FR-16 | Profitability per seller and per agency |
| FR-17 | Alerts: red couriers on the last 7 days, cash gaps, overdue claims, parcels stuck for more than 5 days |
| FR-18 | Export performance tables to Excel and a performance report to PDF |
| FR-19 | Anonymise a recipient's personal data on request |

## 5. Non-functional requirements

| ID | Requirement |
|---|---|
| NFR-01 | Security: hashed passwords (scrypt), signed session token in an `HttpOnly` + `SameSite=Strict` cookie, CSRF header on every write, login throttling, parameterised SQL, server-side authorisation on every endpoint |
| NFR-02 | Privacy: only data needed for delivery is stored; recipients can be anonymised; no third-party scripts, fonts or trackers |
| NFR-03 | Accessibility: WCAG 2.1 AA contrast in light and dark themes, keyboard navigation, visible focus, labelled forms, table alternative for charts |
| NFR-04 | Performance: dashboard API responses under 300 ms on the demo dataset (≈23 000 parcels) |
| NFR-05 | Reliability: every multi-step write runs in a single database transaction; integrity enforced by foreign keys and `CHECK` constraints |
| NFR-06 | Reproducibility: one command to seed a deterministic demo dataset; pinned dependencies |
| NFR-07 | Responsive layout from 390 px to 1920 px wide |

## 6. Business rules

| ID | Rule |
|---|---|
| BR-01 | Allowed status changes follow the state machine in `docs/diagrams`; any other change is rejected with HTTP 409 |
| BR-02 | Assignment, departure and delivery outcomes are recorded through runs only; users can directly trigger reception, cancellation before reception, return decisions and hand-back to the seller |
| BR-03 | A parcel gets at most **3 delivery attempts**. After the third failure it goes to return automatically |
| BR-04 | A return needs a reason. "Refused" and "unreachable" need at least one attempt |
| BR-05 | One run per courier and per day; a run can only be planned for today or later |
| BR-06 | Vehicle capacity per run: bike 25, scooter 40, car 70, van 120 parcels |
| BR-07 | Closing a run requires an outcome for every parcel of the run (no parcel may be left unchecked) |
| BR-08 | Expected cash = sum of COD amounts of the parcels delivered on the run; gap = declared − expected |
| BR-09 | A claim must get a first response within 48 hours; resolving or rejecting it needs a written resolution |
| BR-10 | A COD dispute can only be opened on a delivered parcel; only one open claim per parcel and type |
| BR-11 | Delivery fee and return fee are copied from the seller's tariff when the parcel is created (later tariff changes do not rewrite history) |
| BR-12 | Managers and dispatchers only see their agency; dispatchers never see financial data |
| BR-13 | KPI colours: delivery rate > 75 % green, 65–75 % inclusive yellow, < 65 % red; return rate < 10 % green, 10–20 % inclusive yellow, > 20 % red; no colour below 20 parcels |

## 7. User stories

| ID | Story | Acceptance criteria |
|---|---|---|
| US-01 | As a **logistics manager**, I want to identify sellers with a high return rate so that I can measure their impact on the agency's profitability. | Seller table sortable by return rate; shows revenue, allocated cost, profit and margin; Excel export |
| US-02 | As an **agency manager**, I want to know whether a courier's high return rate comes from him or from the parcels he receives, so that I do not blame him unfairly. | Attribution view shows observed vs mix-adjusted expected rate, significance, top contributing sellers/districts, and a causality warning |
| US-03 | As a **dispatcher**, I want suggested couriers per district when planning tomorrow's runs, so that planning takes minutes. | Planning screen groups ready parcels by district with a suggested courier and capacity bar |
| US-04 | As a **dispatcher**, I want to close a run by checking every parcel and entering the cash handed in, so that cash gaps are detected the same day. | Missing parcels block closing; gap shown immediately; alert raised when gap ≠ 0 |
| US-05 | As a **network director**, I want to compare agencies on delivery rate, returns and margin, so that I can prioritise support. | Agency table with traffic lights and margin; agency filter in the top bar |
| US-06 | As a **dispatcher**, I want to check in a batch of parcels by pasting their tracking codes, so that reception is fast. | Valid codes received; invalid or duplicate codes listed with the reason |
| US-07 | As an **agency manager**, I want to be alerted about overdue claims, so that customers get an answer within 48 hours. | Overdue claims appear in alerts and are flagged in the claims list |
| US-08 | As a **seller-relations officer**, I want to import a CSV file of parcels, so that sellers do not have to type them. | Whole file validated first; line-by-line error report; nothing written if any line is invalid |
| US-09 | As a **network director**, I want to anonymise a recipient's personal data on request, so that we honour privacy rights. | Name, phone and address replaced; action logged; KPIs unchanged |
| US-10 | As an **agency manager**, I want a monthly PDF report, so that I can share results with the direction. | PDF with KPIs, best and worst couriers, alerts and definitions |

## 8. Edge cases handled

- Rates with a zero denominator are shown as "—", never as 0 %.
- Fewer than 20 parcels: no colour and an "insufficient sample" label.
- Recent periods contain parcels still in progress: the open share is shown so that delivery and return rates are not misread.
- Expenses recorded monthly are pro-rated to the selected period.
- A segment benchmark with fewer than 10 parcels falls back to a broader benchmark (district → seller → whole fleet).
- Chi-square tests merge small groups and are reported as "not applicable" when fewer than two groups remain.
- Concurrent writes are serialised with `BEGIN IMMEDIATE`; tracking codes are unique by constraint.

## 9. Scope

**MVP (this version):** everything in section 4.

**Out of scope / future:** courier mobile app with live status updates, map view, PostgreSQL adapter, SMS notifications to recipients, multi-language UI, single sign-on.
