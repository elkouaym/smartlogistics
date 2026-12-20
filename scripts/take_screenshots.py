"""Capture the README screenshots from a running demo server.

Usage (server started with the demo data):
    python scripts/take_screenshots.py --base-url http://127.0.0.1:5000 --out docs/screenshots

It signs in with the demo profiles, plans and starts one run for today (so the end-of-day
check screen has content), then captures each view at the sizes listed in SHOTS.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

# (file name, profile, path, width, height, theme, full page)
SHOTS = [
    ("dashboard-1920.png", "Direction réseau", "/", 1920, 1080, "light", False),
    ("dashboard-dark-1366.png", "Direction réseau", "/", 1366, 768, "dark", False),
    ("return-analysis-1366.png", "Direction réseau", "/analyse-retours?courier=1", 1366, 768, "light", True),
    ("sellers-1366.png", "Chef d'agence", "/vendeurs", 1366, 768, "light", False),
    ("parcels-1366.png", "Chef d'agence", "/colis", 1366, 768, "light", False),
    ("planning-1366.png", "Dispatcher", "/tournees", 1366, 768, "light", False),
    ("pointage-1366.png", "Dispatcher", "{run}", 1366, 768, "light", True),
    ("dashboard-tablet-768.png", "Chef d'agence", "/", 768, 1024, "light", False),
    ("dashboard-mobile-390.png", "Chef d'agence", "/", 390, 844, "light", False),
    ("pointage-mobile-390.png", "Dispatcher", "{run}", 390, 844, "light", False),
]

CREATE_RUN = """async () => {
  const csrf = decodeURIComponent((document.cookie.match(/(?:^|; )sl_csrf=([^;]*)/) || [])[1] || '');
  const headers = { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf };
  const board = await (await fetch('/api/v1/runs/planning')).json();
  const started = board.runs.find((r) => r.status === 'IN_PROGRESS');
  if (started) return started.id;
  const group = board.groups.find((g) => g.suggested_courier_id && g.parcels.length >= 4) || board.groups[0];
  const courier = group.suggested_courier_id || board.couriers.find((c) => c.available).id;
  const created = await (await fetch('/api/v1/runs', { method: 'POST', headers, body: JSON.stringify({
    courier_id: courier, run_date: board.date, parcel_ids: group.parcels.slice(0, 6).map((p) => p.id) }) })).json();
  await fetch(`/api/v1/runs/${created.run.id}/start`, { method: 'POST', headers });
  return created.run.id;
}"""


def fill_pointage(page: Page) -> None:
    """Record a realistic end of day: mostly delivered, one failure, one refusal, 50 DH missing."""
    rows = page.locator(".pointage-row")
    choices = ["Livré", "Livré", "Échec", "Livré", "Refusé", "Livré"]
    for index in range(min(rows.count(), len(choices))):
        row = rows.nth(index)
        row.get_by_text(choices[index], exact=True).click()
        if choices[index] == "Échec":
            row.locator("select").select_option(index=1)
    rest = page.get_by_role("button", name="Marquer les autres comme livrés")
    if rest.is_enabled():
        rest.click()
    expected = page.locator(".cash-summary > div").first.locator(".code").inner_text()
    cents = int("".join(ch for ch in expected if ch.isdigit()))
    page.get_by_label("Montant remis par le livreur (DH)").fill(f"{(cents - 5000) / 100:.2f}".replace(".", ","))


def sign_in(page: Page, base_url: str, profile: str) -> None:
    page.goto(base_url + "/")
    page.get_by_role("button", name=profile).click()
    page.get_by_role("heading", level=1, name="Tableau de bord").wait_for()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:5000")
    parser.add_argument("--out", type=Path, default=Path("docs/screenshots"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    run_path = ""
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for name, profile, path, width, height, theme, full_page in SHOTS:
            context = browser.new_context(
                viewport={"width": width, "height": height}, locale="fr-FR", timezone_id="Africa/Casablanca",
                color_scheme="dark" if theme == "dark" else "light", device_scale_factor=1,
            )
            page = context.new_page()
            sign_in(page, args.base_url, profile)
            if path == "{run}":
                if not run_path:
                    run_path = f"/tournees/{page.evaluate(CREATE_RUN)}"
                path = run_path
            page.goto(args.base_url + path)
            page.wait_for_load_state("networkidle")
            page.wait_for_timeout(400)
            if name.startswith("pointage") and page.locator(".pointage-row").count():
                fill_pointage(page)
                page.locator("body").click(position={"x": 5, "y": 5})  # drop the focus ring before capture
            page.evaluate("window.scrollTo(0, 0)")
            page.wait_for_timeout(200)
            page.screenshot(path=str(args.out / name), full_page=full_page)
            print(f"{name}: {width}x{height} {path}")
            context.close()
        browser.close()


if __name__ == "__main__":
    main()
