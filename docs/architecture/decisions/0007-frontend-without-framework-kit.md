# 0007 — React with esbuild and a hand-written design system

**Status:** accepted · **Date:** 2026-12-20

## Context
The interface had to look like a real logistics tool rather than a template, stay accessible in light and dark themes, and build with the packages available offline (React 19, TypeScript, esbuild).

## Decision
No UI kit and no chart library: a small set of components (table, dialog, tabs, KPI band), SVG charts written for the three data shapes used (stacked days, two rates with thresholds, segment comparison), a 100-line router and one CSS file with design tokens. The visual signature is the "waybill" KPI band inspired by shipping labels; Fira Sans is self-hosted.

## Consequences
- 99 KiB of gzipped JavaScript for the whole app, strict CSP without inline scripts, no third-party requests.
- Every chart has a table view and status colours always come with an icon and a label.
- More code to maintain than with a component library; acceptable at this size.
