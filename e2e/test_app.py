"""User journeys through the real interface (Chromium, French locale)."""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import Page, expect

from conftest import PageProblems, sign_in

PAGES = [
    ("/", "Tableau de bord"),
    ("/colis", "Colis"),
    ("/tournees", "Tournées"),
    ("/reclamations", "Réclamations"),
    ("/analyse-retours", "Analyse des retours"),
    ("/livreurs", "Livreurs"),
    ("/vendeurs", "Vendeurs"),
    ("/agences", "Agences et secteurs"),
    ("/depenses", "Dépenses"),
    ("/parametres", "Paramètres"),
    ("/confidentialite", "Politique de confidentialité"),
    ("/conditions", "Conditions d'utilisation"),
    ("/mentions-legales", "Mentions légales"),
    ("/page-qui-nexiste-pas", "Page introuvable"),
]


def _no_horizontal_scroll(page: Page) -> None:
    overflow = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
    assert overflow <= 0, f"horizontal scroll of {overflow}px on {page.url}"


def test_sign_in_page_has_demo_profiles_and_legal_links(page: Page, base_url: str) -> None:
    page.goto(base_url + "/")
    expect(page.get_by_role("heading", name="Connexion")).to_be_visible()
    expect(page.get_by_role("button", name=re.compile("Direction réseau"))).to_be_visible()
    page.get_by_role("link", name="Confidentialité").click()
    expect(page.get_by_role("heading", level=1, name="Politique de confidentialité")).to_be_visible()
    expect(page.get_by_text("sl_session")).to_be_visible()


def test_wrong_password_shows_an_error(page: Page, base_url: str, problems: PageProblems) -> None:
    problems.allowed.append("/api/v1/auth/login")
    page.goto(base_url + "/")
    page.get_by_label("Adresse e-mail").fill("admin@smartlogistics.example")
    page.get_by_label("Mot de passe").fill("pas-le-bon")
    page.get_by_role("button", name="Se connecter").click()
    expect(page.get_by_text("E-mail ou mot de passe incorrect.")).to_be_visible()


def test_every_page_renders_for_the_network_director(page: Page, base_url: str) -> None:
    sign_in(page, base_url, "Direction réseau")
    for path, title in PAGES:
        page.goto(base_url + path)
        expect(page.get_by_role("heading", level=1, name=title)).to_be_visible()
        page.wait_for_load_state("networkidle")
        _no_horizontal_scroll(page)


@pytest.mark.parametrize("width,height", [(390, 844), (768, 1024)])
def test_small_screens_have_no_horizontal_scroll(page: Page, base_url: str, width: int, height: int) -> None:
    page.set_viewport_size({"width": width, "height": height})
    sign_in(page, base_url, "Chef d'agence")
    for path, title in PAGES[:10]:
        page.goto(base_url + path)
        expect(page.get_by_role("heading", level=1, name=title)).to_be_visible()
        page.wait_for_load_state("networkidle")
        _no_horizontal_scroll(page)
    # The navigation moves into a drawer.
    page.get_by_role("button", name="Ouvrir le menu").click()
    page.get_by_role("link", name="Colis").click()
    expect(page.get_by_role("heading", level=1, name="Colis")).to_be_visible()


def test_dispatcher_does_not_see_finance(page: Page, base_url: str) -> None:
    sign_in(page, base_url, "Dispatcher")
    expect(page.get_by_role("link", name="Dépenses")).to_have_count(0)
    expect(page.get_by_text("Délai moyen de livraison")).to_be_visible()
    page.goto(base_url + "/depenses")
    expect(page.get_by_text("Accès réservé")).to_be_visible()


def test_parcel_detail_shows_its_history(page: Page, base_url: str) -> None:
    sign_in(page, base_url, "Chef d'agence")
    page.get_by_role("link", name="Colis").click()
    page.get_by_role("row", name=re.compile("Ouvrir le colis")).first.click()
    dialog = page.get_by_role("dialog")
    expect(dialog.get_by_role("heading", name=re.compile(r"Colis SL\d{4}-\d{5}"))).to_be_visible()
    expect(dialog.get_by_role("heading", name="Historique")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.get_by_role("dialog")).to_have_count(0)


def test_plan_start_and_close_a_run(page: Page, base_url: str) -> None:
    sign_in(page, base_url, "Dispatcher")
    page.get_by_role("link", name="Tournées").click()
    first_group = page.locator(".sector-group").first
    first_group.locator("input[type=checkbox]").nth(0).check()
    first_group.locator("input[type=checkbox]").nth(1).check()
    courier = page.get_by_label("Livreur", exact=True)
    courier.select_option(index=1)
    name = courier.locator("option:checked").inner_text().split(" — ")[0]
    page.get_by_role("button", name="Créer la tournée").click()
    expect(page.get_by_text("Tournée créée")).to_be_visible()

    page.locator(".run-card", has_text=name).click()
    expect(page.get_by_role("heading", level=1, name=f"Tournée de {name}")).to_be_visible()
    page.get_by_role("button", name="Démarrer la tournée").click()
    page.get_by_role("dialog").get_by_role("button", name="Démarrer").click()
    expect(page.get_by_role("heading", name="Pointage de fin de journée")).to_be_visible()

    page.get_by_role("button", name="Marquer les autres comme livrés").click()
    expected = page.locator(".cash-summary > div").first.locator(".code").inner_text()
    amount = expected.replace("DH", "").replace("\u202f", "").replace("\u00a0", "").replace(" ", "").strip()
    page.get_by_label("Montant remis par le livreur (DH)").fill(amount)
    expect(page.get_by_text("Caisse juste")).to_be_visible()
    page.get_by_role("button", name="Clôturer la tournée").click()
    expect(page.get_by_text("Tournée clôturée").first).to_be_visible()
    expect(page.get_by_text("Clôturée", exact=True).first).to_be_visible()


def test_closing_needs_every_parcel_checked(page: Page, base_url: str) -> None:
    sign_in(page, base_url, "Dispatcher")
    page.get_by_role("link", name="Tournées").click()
    group = page.locator(".sector-group").last
    group.locator("input[type=checkbox]").first.check()
    page.get_by_label("Livreur", exact=True).select_option(index=2)
    page.get_by_role("button", name="Créer la tournée").click()
    expect(page.get_by_text("Tournée créée")).to_be_visible()
    page.locator(".run-card", has_text="Planifiée").first.click()
    page.get_by_role("button", name="Démarrer la tournée").click()
    page.get_by_role("dialog").get_by_role("button", name="Démarrer").click()
    page.get_by_role("button", name="Clôturer la tournée").click()
    expect(page.get_by_text(re.compile(r"colis sans résultat"))).to_be_visible()


def test_return_analysis_separates_courier_and_portfolio(page: Page, base_url: str) -> None:
    sign_in(page, base_url, "Direction réseau")
    page.get_by_role("link", name="Analyse des retours").click()
    page.get_by_label("Livreur", exact=True).select_option(label="Karim T. — Casablanca Centre")
    expect(page.get_by_role("heading", name="Excès non expliqué par le portefeuille")).to_be_visible()
    expect(page.get_by_text("Corrélation, pas causalité")).to_be_visible()
    page.get_by_role("tab", name="Vendeurs").click()
    expect(page.get_by_role("tab", name="Vendeurs")).to_have_attribute("aria-selected", "true")
    page.get_by_role("button", name="Afficher le tableau").last.click()
    expect(page.get_by_role("columnheader", name="Retours attendus")).to_be_visible()


def test_claim_can_be_created_and_answered(page: Page, base_url: str) -> None:
    sign_in(page, base_url, "Chef d'agence")
    page.get_by_role("link", name="Colis").click()
    code = page.get_by_role("row", name=re.compile("Ouvrir le colis")).first.locator(".code").first.inner_text()
    page.get_by_role("link", name="Réclamations").click()
    page.get_by_role("button", name="Nouvelle réclamation").click()
    form = page.get_by_role("dialog", name="Nouvelle réclamation")
    form.get_by_label("Code de suivi").fill(code)
    form.get_by_label("Motif").select_option(index=1)
    form.get_by_label("Description").fill("Le destinataire signale un emballage abîmé à la livraison.")
    form.get_by_role("button", name="Enregistrer la réclamation").click()
    drawer = page.get_by_role("dialog", name=re.compile("Réclamation n°"))
    expect(drawer).to_be_visible()
    drawer.get_by_label("Nouvelle étape").select_option(label="En traitement")
    drawer.get_by_role("button", name="Enregistrer").click()
    expect(page.get_by_text("Réclamation mise à jour")).to_be_visible()


def test_dark_theme_is_remembered(page: Page, base_url: str) -> None:
    sign_in(page, base_url, "Direction réseau")
    page.get_by_role("link", name="Paramètres").click()
    page.get_by_role("button", name="Sombre").click()
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    page.reload()
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")


def test_keyboard_users_can_skip_to_content(page: Page, base_url: str) -> None:
    sign_in(page, base_url, "Direction réseau")
    page.keyboard.press("Tab")
    skip = page.get_by_role("link", name="Aller au contenu")
    expect(skip).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.locator("main#main")).to_be_focused()


def test_exports_are_real_files(page: Page, base_url: str) -> None:
    sign_in(page, base_url, "Direction réseau")
    page.get_by_role("link", name="Paramètres").click()
    with page.expect_download() as pdf:
        page.get_by_role("link", name="Rapport de synthèse (PDF)").click()
    assert pdf.value.suggested_filename.endswith(".pdf")
    with page.expect_download() as xlsx:
        page.get_by_role("link", name="Vendeurs (Excel)").click()
    assert xlsx.value.suggested_filename.endswith(".xlsx")
