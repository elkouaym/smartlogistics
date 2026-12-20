"""End-to-end fixtures: a real server on a freshly seeded database, driven by Chromium.

The demo data is anchored on yesterday, so "today" has no run yet: a test can plan, start and
close a run whatever the day of the week. Requires the frontend build (frontend/dist).
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import urllib.request
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path

import pytest
from playwright.sync_api import Browser, BrowserContext, ConsoleMessage, Page, Playwright, Response, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
DIST = ROOT / "frontend" / "dist" / "index.html"


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.fixture(scope="session")
def base_url(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    if not DIST.exists():
        pytest.exit("frontend/dist is missing: run `npm run build` in frontend/ first.", returncode=2)
    database = tmp_path_factory.mktemp("e2e") / "e2e.db"
    env = {
        **os.environ,
        "SL_ENV": "development",
        "SL_DATABASE_PATH": str(database),
        "SL_DEMO_MODE": "true",
        "SL_SECRET_KEY": "e2e-only-secret-not-used-anywhere-else",
        "SL_AUTO_MIGRATE": "true",
    }
    anchor = (date.today() - timedelta(days=1)).isoformat()
    subprocess.run(
        [sys.executable, "-m", "smartlogistics.manage", "init-db", "--reset", "--seed", "--anchor", anchor],
        cwd=BACKEND, env=env, check=True, capture_output=True,
    )
    port = _free_port()
    log = (tmp_path_factory.getbasetemp() / "server.log").open("w")
    server = subprocess.Popen(
        [sys.executable, "-m", "smartlogistics.manage", "run", "--host", "127.0.0.1", "--port", str(port)],
        cwd=BACKEND, env=env, stdout=log, stderr=subprocess.STDOUT,
    )
    url = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 30
    while True:
        try:
            with urllib.request.urlopen(f"{url}/api/v1/health", timeout=2) as response:
                if response.status == 200:
                    break
        except OSError:
            if server.poll() is not None or time.monotonic() > deadline:
                server.kill()
                raise RuntimeError(f"server did not start, see {log.name}") from None
            time.sleep(0.2)
    yield url
    server.terminate()
    try:
        server.wait(timeout=10)
    except subprocess.TimeoutExpired:
        server.kill()
    log.close()


@pytest.fixture(scope="session")
def playwright_instance() -> Iterator[Playwright]:
    with sync_playwright() as instance:
        yield instance


@pytest.fixture(scope="session")
def browser(playwright_instance: Playwright) -> Iterator[Browser]:
    browser = playwright_instance.chromium.launch()
    yield browser
    browser.close()


class PageProblems:
    """Console errors, uncaught exceptions and failed requests seen by a page."""

    def __init__(self) -> None:
        self.items: list[str] = []
        self.allowed: list[str] = []

    def console(self, message: ConsoleMessage) -> None:
        source = str(message.location.get("url", ""))
        if message.type == "error" and not any(part in source for part in self.allowed):
            self.items.append(f"console: {message.text} ({source})")

    def response(self, response: Response) -> None:
        if response.status >= 400 and not any(part in response.url for part in self.allowed):
            self.items.append(f"HTTP {response.status} {response.request.method} {response.url}")


@pytest.fixture()
def context(browser: Browser) -> Iterator[BrowserContext]:
    context = browser.new_context(
        viewport={"width": 1366, "height": 768}, locale="fr-FR", timezone_id="Africa/Casablanca"
    )
    yield context
    context.close()


@pytest.fixture()
def problems() -> PageProblems:
    return PageProblems()


@pytest.fixture()
def page(context: BrowserContext, problems: PageProblems) -> Iterator[Page]:
    page = context.new_page()
    page.on("console", problems.console)
    page.on("pageerror", lambda error: problems.items.append(f"pageerror: {error}"))
    page.on("response", problems.response)
    yield page
    assert problems.items == [], "\n".join(problems.items)


def sign_in(page: Page, base_url: str, profile: str) -> None:
    """One-click demo sign-in ('Direction réseau', "Chef d'agence" or 'Dispatcher')."""
    page.goto(base_url + "/")
    page.get_by_role("button", name=profile).click()
    page.get_by_role("heading", level=1, name="Tableau de bord").wait_for()
