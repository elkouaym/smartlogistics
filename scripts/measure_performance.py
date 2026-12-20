"""Measure load metrics of the main screens in Chromium (local server, no throttling).

Usage: python scripts/measure_performance.py --base-url http://127.0.0.1:5000
Reports time to first byte, DOMContentLoaded, Largest Contentful Paint and Cumulative Layout
Shift as observed by the browser. These are local measurements, not a Lighthouse score.
"""

from __future__ import annotations

import argparse
import statistics

from playwright.sync_api import sync_playwright

# Runs before the page's own scripts on every navigation (an init script is plain code, not a function).
OBSERVE = """(() => {
  window.__lcp = 0; window.__cls = 0;
  new PerformanceObserver((list) => { for (const e of list.getEntries()) window.__lcp = e.startTime; })
    .observe({ type: 'largest-contentful-paint', buffered: true });
  new PerformanceObserver((list) => { for (const e of list.getEntries()) if (!e.hadRecentInput) window.__cls += e.value; })
    .observe({ type: 'layout-shift', buffered: true });
})();"""

READ = """() => {
  const nav = performance.getEntriesByType('navigation')[0];
  return { ttfb: nav.responseStart, dcl: nav.domContentLoadedEventEnd, lcp: window.__lcp, cls: window.__cls };
}"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:5000")
    parser.add_argument("--runs", type=int, default=5)
    args = parser.parse_args()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(viewport={"width": 1366, "height": 768}, locale="fr-FR")
        page = context.new_page()
        page.add_init_script(OBSERVE)
        page.goto(args.base_url + "/")
        page.get_by_role("button", name="Direction réseau").click()
        page.get_by_role("heading", level=1, name="Tableau de bord").wait_for()
        for path in ["/", "/colis", "/analyse-retours?courier=1"]:
            samples = []
            for _ in range(args.runs):
                page.goto(args.base_url + path)
                page.wait_for_load_state("networkidle")
                page.wait_for_timeout(500)
                samples.append(page.evaluate(READ))
            median = {key: statistics.median(s[key] for s in samples) for key in samples[0]}
            print(f"{path:28s} TTFB {median['ttfb']:6.0f} ms  DCL {median['dcl']:6.0f} ms  "
                  f"LCP {median['lcp']:6.0f} ms  CLS {median['cls']:.3f}  (median of {args.runs})")
        browser.close()


if __name__ == "__main__":
    main()
