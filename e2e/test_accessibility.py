"""Automated accessibility checks run in the browser (no external service).

Measured on the rendered pages, in light and dark themes:
- text contrast against the actual background (WCAG 2.1 AA: 4.5:1, 3:1 for large text);
- every form control, button and link has an accessible name;
- one <h1> per page, a page language and no duplicate ids.
This complements, but does not replace, a manual review with a screen reader.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import Page

from conftest import sign_in

AUDIT = r"""() => {
  const parse = (value) => {
    let m = value.match(/rgba?\(([\d.]+),\s*([\d.]+),\s*([\d.]+)(?:,\s*([\d.]+))?\)/);
    if (m) return [+m[1], +m[2], +m[3], m[4] === undefined ? 1 : +m[4]];
    m = value.match(/color\(srgb ([\d.]+) ([\d.]+) ([\d.]+)(?: \/ ([\d.]+))?\)/);
    if (m) return [m[1] * 255, m[2] * 255, m[3] * 255, m[4] === undefined ? 1 : +m[4]];
    return null;
  };
  const blend = (top, bottom) => {
    const a = top[3];
    return [top[0] * a + bottom[0] * (1 - a), top[1] * a + bottom[1] * (1 - a), top[2] * a + bottom[2] * (1 - a), 1];
  };
  const background = (el) => {
    const layers = [];
    for (let node = el; node; node = node.parentElement) {
      const bg = parse(getComputedStyle(node).backgroundColor);
      if (bg && bg[3] > 0) { layers.push(bg); if (bg[3] >= 1) break; }
    }
    let color = [255, 255, 255, 1];
    if (layers.length && layers[layers.length - 1][3] >= 1) color = layers.pop();
    while (layers.length) color = blend(layers.pop(), color);
    return color;
  };
  const luminance = (c) => {
    const [r, g, b] = c.slice(0, 3).map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const ratio = (a, b) => { const [l1, l2] = [luminance(a), luminance(b)].sort((x, y) => y - x); return (l1 + 0.05) / (l2 + 0.05); };
  const visible = (el) => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none' && !el.closest('[aria-hidden="true"], .sr-only, dialog:not([open])'); };
  const problems = [];
  const seen = new Set();
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let text = walker.nextNode(); text; text = walker.nextNode()) {
    const el = text.parentElement;
    if (!el || seen.has(el) || !text.textContent.trim() || !visible(el)) continue;
    seen.add(el);
    if (el.closest('svg')) continue; // chart labels are checked with the palette validator
    const style = getComputedStyle(el);
    const fg = parse(style.color);
    if (!fg) continue;
    const bg = background(el);
    const color = fg[3] < 1 ? blend(fg, bg) : fg;
    const disabled = el.closest('button:disabled, [aria-disabled="true"], option');
    if (disabled) continue; // WCAG exempts inactive controls
    const size = parseFloat(style.fontSize);
    const large = size >= 24 || (size >= 18.66 && parseInt(style.fontWeight, 10) >= 700);
    const value = ratio(color, bg);
    if (value < (large ? 3 : 4.5)) problems.push(`contrast ${value.toFixed(2)} for "${text.textContent.trim().slice(0, 40)}" (${style.color} on rgb(${bg.slice(0, 3).map(Math.round)}))`);
  }
  const name = (el) => (el.getAttribute('aria-label') || el.getAttribute('aria-labelledby') && document.getElementById(el.getAttribute('aria-labelledby'))?.textContent || el.textContent || el.getAttribute('title') || '').trim();
  for (const control of document.querySelectorAll('input:not([type=hidden]), select, textarea')) {
    if (!visible(control) && control.type !== 'radio' && control.type !== 'checkbox') continue;
    const labelled = control.labels?.length || control.getAttribute('aria-label') || control.getAttribute('aria-labelledby');
    if (!labelled) problems.push(`unlabelled ${control.tagName.toLowerCase()} ${control.name || control.id}`);
  }
  for (const el of document.querySelectorAll('button, a[href]')) {
    if (visible(el) && !name(el)) problems.push(`${el.tagName.toLowerCase()} without an accessible name: ${el.outerHTML.slice(0, 80)}`);
  }
  const h1 = [...document.querySelectorAll('h1')].filter(visible).length;
  if (h1 !== 1) problems.push(`${h1} visible h1`);
  if (!document.documentElement.lang) problems.push('missing lang');
  const ids = [...document.querySelectorAll('[id]')].map((el) => el.id);
  const dupes = ids.filter((id, i) => ids.indexOf(id) !== i);
  if (dupes.length) problems.push(`duplicate ids: ${[...new Set(dupes)].join(', ')}`);
  return problems;
}"""

PAGES = ["/", "/colis", "/tournees", "/reclamations", "/analyse-retours?courier=1", "/vendeurs", "/depenses", "/parametres", "/confidentialite"]


def _audit(page: Page) -> list[str]:
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(250)
    return list(page.evaluate(AUDIT))


def test_sign_in_page_is_accessible(page: Page, base_url: str) -> None:
    page.goto(base_url + "/")
    page.get_by_role("heading", name="Connexion").wait_for()
    assert _audit(page) == []


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_application_pages_are_accessible(page: Page, base_url: str, theme: str) -> None:
    page.emulate_media(color_scheme=theme)
    sign_in(page, base_url, "Chef d'agence")
    report: dict[str, list[str]] = {}
    for path in PAGES:
        page.goto(base_url + path)
        page.get_by_role("heading", level=1).wait_for()
        found = _audit(page)
        if found:
            report[path] = found
    assert report == {}, "\n".join(f"{path}: {item}" for path, items in report.items() for item in items)
