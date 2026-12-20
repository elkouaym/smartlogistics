"""Excel export of a performance table, with a definitions sheet."""

from __future__ import annotations

from datetime import date
from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

DIMENSION_TITLES = {
    "courier": "Livreur",
    "seller": "Vendeur",
    "agency": "Agence",
    "sector": "Secteur",
    "category": "Catégorie",
}
RAG_LABELS = {"GREEN": "Vert", "YELLOW": "Jaune", "RED": "Rouge", "INSUFFICIENT": "Échantillon insuffisant", "NA": "—"}
_RAG_FILLS = {"GREEN": "E3F4EA", "YELLOW": "FFF1CC", "RED": "FCE4E1"}
_HEADER_FILL = PatternFill("solid", fgColor="16212B")
_THIN = Side(style="thin", color="D5DCE1")

DEFINITIONS = [
    ("Cohorte", "Un colis appartient au jour de sa prise en charge en agence ; son résultat est son statut actuel."),
    ("Colis pris en charge", "Colis reçus en agence sur la période, hors annulations."),
    ("Taux de livraison", "Livrés / colis pris en charge. Vert > 75 %, jaune 65–75 % inclus, rouge < 65 %."),
    ("Taux de retour", "Retours (en cours ou effectués) / colis pris en charge. Vert < 10 %, jaune 10–20 % inclus, rouge > 20 %."),
    ("Échantillon insuffisant", "Moins de 20 colis : aucune couleur n'est attribuée."),
    ("Chiffre d'affaires", "Frais de livraison des colis livrés + frais de retour des colis retournés."),
    ("Coût alloué", "Colis finalisés × coût unitaire de traitement de l'agence (dépenses mensuelles proratisées)."),
    ("Marge", "(Chiffre d'affaires − coût alloué) / chiffre d'affaires."),
]


def _fr_date(value: str) -> str:
    return date.fromisoformat(value).strftime("%d/%m/%Y")


def performance_workbook(data: dict[str, Any], scope_label: str, demo: bool) -> bytes:
    dimension = data["dimension"]
    finance = bool(data["finance"])
    wb = Workbook()
    ws = wb.active
    ws.title = "Performance"
    ws["A1"] = f"SmartLogistics — performance par {DIMENSION_TITLES[dimension].lower()} ({scope_label})"
    ws["A1"].font = Font(bold=True, size=14)
    period = data["period"]
    ws["A2"] = f"Période du {_fr_date(period['from'])} au {_fr_date(period['to'])} — cohorte par date de prise en charge"
    if demo:
        ws["A3"] = "Données de démonstration fictives."
        ws["A3"].font = Font(italic=True, color="4E5D69")

    headers = [
        DIMENSION_TITLES[dimension],
        "Agence",
        "Colis pris en charge",
        "Livrés",
        "Retours",
        "En cours",
        "Taux de livraison",
        "Statut livraison",
        "Taux de retour",
        "Statut retour",
        "Délai moyen (h)",
        "Succès au 1er passage",
    ]
    if finance:
        headers += ["Chiffre d'affaires (DH)", "Coût alloué (DH)", "Résultat (DH)", "Marge"]
    header_row = 5
    for col, title in enumerate(headers, start=1):
        cell = ws.cell(row=header_row, column=col, value=title)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = _HEADER_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="center")

    for index, item in enumerate(data["rows"], start=header_row + 1):
        values: list[Any] = [
            item["label"],
            item.get("agency_name") or "",
            item["volume"],
            item["delivered"],
            item["returns"],
            item["open"],
            item["delivery_rate"],
            RAG_LABELS[item["delivery_rag"]],
            item["return_rate"],
            RAG_LABELS[item["return_rag"]],
            round(item["avg_delivery_hours"], 1) if item["avg_delivery_hours"] is not None else None,
            item["first_attempt_rate"],
        ]
        if finance:
            values += [
                item["revenue_cents"] / 100,
                item["cost_cents"] / 100,
                item["profit_cents"] / 100,
                item["margin"],
            ]
        for col, value in enumerate(values, start=1):
            cell = ws.cell(row=index, column=col, value=value)
            cell.border = Border(bottom=_THIN)
        for col in (7, 9, 12):
            ws.cell(row=index, column=col).number_format = "0.0%"
        ws.cell(row=index, column=11).number_format = "0.0"
        for col, rag_key in ((8, "delivery_rag"), (10, "return_rag")):
            fill = _RAG_FILLS.get(item[rag_key])
            if fill:
                ws.cell(row=index, column=col).fill = PatternFill("solid", fgColor=fill)
        if finance:
            for col in (13, 14, 15):
                ws.cell(row=index, column=col).number_format = "#,##0.00"
            ws.cell(row=index, column=16).number_format = "0.0%"

    ws.freeze_panes = ws.cell(row=header_row + 1, column=2)
    last_row = header_row + max(1, len(data["rows"]))
    ws.auto_filter.ref = f"A{header_row}:{get_column_letter(len(headers))}{last_row}"
    widths = [26, 20, 14, 10, 10, 10, 14, 18, 14, 18, 14, 16, 18, 16, 16, 10]
    for col, width in enumerate(widths[: len(headers)], start=1):
        ws.column_dimensions[get_column_letter(col)].width = width
    ws.row_dimensions[header_row].height = 32

    defs = wb.create_sheet("Définitions")
    defs["A1"] = "Définitions des indicateurs"
    defs["A1"].font = Font(bold=True, size=13)
    for row, (term, text) in enumerate(DEFINITIONS, start=3):
        defs.cell(row=row, column=1, value=term).font = Font(bold=True)
        defs.cell(row=row, column=2, value=text).alignment = Alignment(wrap_text=True, vertical="top")
    defs.column_dimensions["A"].width = 26
    defs.column_dimensions["B"].width = 100

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()
