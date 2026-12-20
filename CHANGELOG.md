# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- Sign-in page: animated 3D illustration of a delivery van on an avenue (three.js, self-hosted models, lazy-loaded, desktop only). It has a visible pause button, honours `prefers-reduced-motion`, pauses when hidden or off screen, and falls back to nothing when WebGL is unavailable. Authentication logic and the Content-Security-Policy are unchanged.

## [0.1.0] — 2026-12-20

First release.

### Added
- Parcels: registration, CSV import (all-or-nothing with line errors), check-in at the agency, search with filters, detail with full status history, manual steps guarded by a state machine.
- Runs: daily planning by district with a suggested courier and vehicle capacity check, start on the day, end-of-day check of every parcel, automatic return after the third failed attempt, cash reconciliation with gap.
- Claims with a 48-hour first-response commitment and overdue tracking.
- Expenses by agency and category, pro-rated per period.
- Analytics: delivery, return and open rates by intake cohort with green / amber / red thresholds, daily and monthly series, performance by courier, seller, agency, district and category, cost per delivered parcel and seller profitability, alerts.
- Return attribution: courier effect versus parcel mix by indirect standardisation, chi-square tests by seller, district and category, worded as associations.
- Excel and PDF exports.
- Roles: network director, agency manager, dispatcher, with agency scope and no financial data for dispatchers.
- Light and dark themes, responsive layout from 390 px, keyboard navigation, privacy policy, terms and legal notice.
- Demo data generator (90 days, about 24,000 parcels) with planted patterns.
- 120 backend tests, 17 end-to-end and accessibility tests, 7 frontend unit tests, OpenAPI 3.1 document, UML diagrams.
