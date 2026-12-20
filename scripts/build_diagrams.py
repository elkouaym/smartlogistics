#!/usr/bin/env python3
"""Render docs/diagrams/src/*.mmd to SVG with mermaid-cli and rebuild docs/diagrams/README.md.

Usage: python scripts/build_diagrams.py   (requires `mmdc`: npm i -g @mermaid-js/mermaid-cli)
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "docs" / "diagrams" / "src"
OUT = ROOT / "docs" / "diagrams"
TITLES = {
    "01-use-cases": "Use cases",
    "02-domain-classes": "Domain class diagram",
    "03-parcel-lifecycle": "Parcel lifecycle (state machine)",
    "04-sequence-close-run": "Sequence — closing a run (pointage + cash reconciliation)",
    "05-sequence-login": "Sequence — sign-in and CSRF protection",
    "06-activity-daily-operations": "Activity — a day in an agency",
    "07-components": "Component diagram",
    "08-deployment": "Deployment diagram",
    "09-erd": "Entity-relationship diagram",
    "10-analytics-dataflow": "Analytics data flow",
}


def main() -> int:
    mmdc = shutil.which("mmdc")
    if mmdc is None:
        print("mmdc not found: npm i -g @mermaid-js/mermaid-cli", file=sys.stderr)
        return 1
    config = ROOT / "scripts" / "puppeteer-config.json"
    sections = [
        "# UML and architecture diagrams\n",
        "Sources are in [`src/`](src) (Mermaid). GitHub renders the code blocks below; "
        "SVG exports sit next to this file. Regenerate with `python scripts/build_diagrams.py`.\n",
    ]
    for source in sorted(SRC.glob("*.mmd")):
        target = OUT / f"{source.stem}.svg"
        subprocess.run([mmdc, "-q", "-p", str(config), "-i", str(source), "-o", str(target), "-b", "white"], check=True)
        title = TITLES.get(source.stem, source.stem)
        code = source.read_text(encoding="utf-8").rstrip()
        sections.append(f"\n## {title}\n\n```mermaid\n{code}\n```\n\nSVG: [{target.name}]({target.name})\n")
        print(f"rendered {target.relative_to(ROOT)}")
    (OUT / "README.md").write_text("".join(sections), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
