# Legal and accessibility audit (20 points)

Audit of the demo application on 2026-12-20, against Moroccan law 09-08 (personal data, CNDP), the GDPR for people in the EU and WCAG 2.1 AA. **Result: 20 / 20 points addressed** — 16 implemented in the product (point 17 for the demo only), 4 not applicable to an internal tool without payments, marketing or e-mails, and stated as such in the terms. This is a self-assessment by the project author, not legal advice; a company deploying the application must complete the publisher details and review it with its own counsel.

| # | Point | Status | Where |
|---|---|---|---|
| 1 | Privacy policy: data, purposes, legal bases, retention, rights, authority | Done | `/confidentialite` (`frontend/src/pages/LegalPages.tsx`) |
| 2 | No dark patterns | Done | No pre-ticked box; destructive actions (anonymise, delete an expense, start a run) use a confirmation dialog where "Annuler" is as visible as the action; no countdowns or scarcity messages |
| 3 | No hidden fees | Not applicable | No purchase in the app. Seller fees are shown on every parcel |
| 4 | No fake reviews, ratings or client logos | Done | None anywhere; the sign-in page shows the app's own thresholds, not statistics |
| 5 | Cookie policy | Done | Table of every cookie and storage key with purpose and lifetime in the privacy policy |
| 6 | Consent banner, no non-essential tracker before consent | Done | Only strictly necessary storage (session, CSRF, theme, filters); no analytics or advertising tracker, so no consent is collected. The CSP `default-src 'self'` blocks any third-party script |
| 7 | No unproven claims | Done | No "n°1" or invented figures; market figures in the README cite their sources |
| 8 | Terms of use | Done | `/conditions` |
| 9 | Refund / cancellation policy | Not applicable | Stated in the terms: no payment, subscription or purchase |
| 10 | Third-party SDK audit | Done | Zero third-party request: fonts self-hosted, no CDN, no analytics, no maps or embeds (enforced by CSP). The sign-in illustration bundles three.js 0.187.0 (MIT) and its own 3D models from the same origin; the strict CSP was not relaxed |
| 11 | Alternative text | Done | No content image; charts are `role="img"` with a text summary and a table view; decorative icons are `aria-hidden`; the sign-in 3D scene is a `role="img"` canvas with a text description and a visible pause button, and respects `prefers-reduced-motion` |
| 12 | Form consents per purpose | Not applicable | No marketing or optional processing; forms serve the delivery contract. Recipient fields carry a minimisation hint |
| 13 | Data minimisation | Done | Recipient: name, phone, address only; no ID card, no e-mail; audit log stores counts, never phone numbers |
| 14 | Colour contrast AA | Done | Measured by `e2e/test_accessibility.py` on 10 pages in light and dark themes (4.5:1 text, 3:1 large text) |
| 15 | Age / minors | Done | Professional tool for adult employees; stated in the policy and the terms; no data about children |
| 16 | Keyboard navigation | Done | Skip link, visible focus, logical order, Escape closes dialogs and the phone menu, arrow keys in tabs, table rows open with Enter; covered by an end-to-end test |
| 17 | Company / publisher details | Done for the demo | `/mentions-legales`: author and contact; explains that an operating company must add its name, address, ICE and RC |
| 18 | Unsubscribe | Not applicable | No newsletter or commercial e-mail is sent; stated in the terms |
| 19 | Font and image licences | Done | Fira Sans under SIL OFL 1.1 credited in the legal notice and `LICENSE`; icons drawn for the project; the 3D van and parcel models were built procedurally for the project (no third-party asset); three.js is MIT-licensed |
| 20 | Data deletion request | Done | Admin anonymisation (`POST /api/v1/privacy/anonymize`, Settings page); 30-day response commitment in the policy |
