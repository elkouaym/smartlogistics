"""One-to-two page PDF performance report (A4) built with ReportLab's standard fonts."""

from __future__ import annotations

from datetime import date
from io import BytesIO
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .excel import RAG_LABELS

_INK = colors.HexColor("#16212B")
_MUTED = colors.HexColor("#4E5D69")
_RULE = colors.HexColor("#D5DCE1")
_RAG = {"GREEN": colors.HexColor("#E3F4EA"), "YELLOW": colors.HexColor("#FFF1CC"), "RED": colors.HexColor("#FCE4E1")}


def _pct(value: float | None) -> str:
    return "—" if value is None else f"{100 * value:.1f} %".replace(".", ",")


def _mad(cents: float | None) -> str:
    if cents is None:
        return "—"
    return f"{cents / 100:,.2f}".replace(",", " ").replace(".", ",") + " DH"


def _num(value: float | None, digits: int = 0) -> str:
    if value is None:
        return "—"
    return f"{value:,.{digits}f}".replace(",", " ").replace(".", ",")


def _fr_date(value: str) -> str:
    return date.fromisoformat(value).strftime("%d/%m/%Y")


def _table(rows: list[list[Any]], widths: list[float], rag_cells: list[tuple[int, int, str]] | None = None) -> Table:
    table = Table(rows, colWidths=widths, hAlign="LEFT")
    style = [
        ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 9),
        ("FONT", (0, 1), (-1, -1), "Helvetica", 9),
        ("TEXTCOLOR", (0, 0), (-1, -1), _INK),
        ("LINEABOVE", (0, 0), (-1, 0), 1.5, _INK),
        ("LINEBELOW", (0, 0), (-1, 0), 0.5, _INK),
        ("LINEBELOW", (0, 1), (-1, -1), 0.25, _RULE),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
    for col, row, rag in rag_cells or []:
        if rag in _RAG:
            style.append(("BACKGROUND", (col, row), (col, row), _RAG[rag]))
    table.setStyle(TableStyle(style))
    return table


def performance_report(
    overview: dict[str, Any],
    couriers: dict[str, Any],
    alerts: dict[str, Any],
    scope_label: str,
    demo: bool,
    generated_at: str,
) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
        title="SmartLogistics — rapport de performance", author="SmartLogistics",
    )
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=styles["Heading1"], fontName="Helvetica-Bold", fontSize=17, textColor=_INK, spaceAfter=2)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=11.5, textColor=_INK, spaceBefore=10, spaceAfter=4)
    body = ParagraphStyle("body", parent=styles["BodyText"], fontName="Helvetica", fontSize=9, leading=12, textColor=_INK)
    muted = ParagraphStyle("muted", parent=body, textColor=_MUTED, fontSize=8, leading=10)

    period = overview["period"]
    k, p = overview["kpis"], overview["previous_kpis"]
    story: list[Any] = [
        Paragraph("Rapport de performance", h1),
        Paragraph(
            f"{scope_label} — du {_fr_date(period['from'])} au {_fr_date(period['to'])} "
            f"({period['days']} jours). Généré le {generated_at[:16].replace(' ', ' à ')}.",
            muted,
        ),
    ]
    if demo:
        story.append(Paragraph("Données de démonstration fictives.", muted))

    story.append(Paragraph("Indicateurs clés", h2))
    kpi_rows = [
        ["Indicateur", "Période", "Période précédente"],
        ["Colis pris en charge", _num(k["volume"]), _num(p["volume"])],
        ["Taux de livraison", f"{_pct(k['delivery_rate'])} ({RAG_LABELS[k['delivery_rag']].lower()})", _pct(p["delivery_rate"])],
        ["Taux de retour", f"{_pct(k['return_rate'])} ({RAG_LABELS[k['return_rag']].lower()})", _pct(p["return_rate"])],
        ["Part en cours", _pct(k["open_rate"]), _pct(p["open_rate"])],
        ["Délai moyen de livraison", f"{_num(k['avg_delivery_hours'], 1)} h", f"{_num(p['avg_delivery_hours'], 1)} h"],
        ["Succès au premier passage", _pct(k["first_attempt_rate"]), _pct(p["first_attempt_rate"])],
        ["Réclamations pour 100 colis", _num(k["claims_per_100"], 2), _num(p["claims_per_100"], 2)],
    ]
    story.append(_table(kpi_rows, [70 * mm, 50 * mm, 50 * mm], [(1, 2, k["delivery_rag"]), (1, 3, k["return_rag"])]))

    finance, previous_finance = overview.get("finance"), overview.get("previous_finance")
    if finance and previous_finance:
        story.append(Paragraph("Finances", h2))
        rows = [
            ["Indicateur", "Période", "Période précédente"],
            ["Chiffre d'affaires", _mad(finance["revenue_cents"]), _mad(previous_finance["revenue_cents"])],
            ["Dépenses (proratisées)", _mad(finance["expenses_cents"]), _mad(previous_finance["expenses_cents"])],
            ["Résultat", _mad(finance["profit_cents"]), _mad(previous_finance["profit_cents"])],
            ["Marge", _pct(finance["margin"]), _pct(previous_finance["margin"])],
            ["Coût par colis livré", _mad(finance["cost_per_delivery_cents"]), _mad(previous_finance["cost_per_delivery_cents"])],
        ]
        story.append(_table(rows, [70 * mm, 50 * mm, 50 * mm]))

    ranked = [r for r in couriers["rows"] if r["return_rag"] not in ("INSUFFICIENT", "NA")]
    ranked.sort(key=lambda r: r["return_rate"] or 0, reverse=True)
    if ranked:
        story.append(Paragraph("Livreurs : taux de retour les plus élevés et les plus bas", h2))
        rows = [["Livreur", "Agence", "Colis", "Livraison", "Retour"]]
        rag_cells = []
        selection = ranked[:5] + [r for r in ranked[-5:] if r not in ranked[:5]]
        for index, r in enumerate(selection, start=1):
            rows.append([r["label"], r["agency_name"] or "", _num(r["volume"]), _pct(r["delivery_rate"]), _pct(r["return_rate"])])
            rag_cells += [(3, index, r["delivery_rag"]), (4, index, r["return_rag"])]
        story.append(_table(rows, [48 * mm, 46 * mm, 22 * mm, 27 * mm, 27 * mm], rag_cells))

    story.append(Paragraph("Alertes", h2))
    if alerts["alerts"]:
        for alert in alerts["alerts"][:10]:
            story.append(Paragraph(f"<b>{alert['title']}</b> — {alert['detail']}", body))
    else:
        story.append(Paragraph("Aucune alerte sur la période.", body))

    story += [
        Spacer(1, 8),
        Paragraph(
            "Définitions : un colis appartient au jour de sa prise en charge en agence ; son résultat est son statut "
            "actuel. Taux de livraison : vert au-dessus de 75 %, jaune de 65 à 75 % inclus, rouge sous 65 %. "
            "Taux de retour : vert sous 10 %, jaune de 10 à 20 % inclus, rouge au-dessus de 20 %. "
            "Aucune couleur en dessous de 20 colis. Les dépenses mensuelles sont proratisées sur la période.",
            muted,
        ),
    ]
    doc.build(story)
    return buffer.getvalue()
