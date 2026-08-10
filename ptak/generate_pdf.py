#!/usr/bin/env python3
"""Generate PDF of companies verified to offer leather apparel."""
from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

pdfmetrics.registerFont(TTFont("DejaVu", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
pdfmetrics.registerFont(
    TTFont("DejaVuBold", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
)

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "leather_apparel_companies.pdf"

# Verified: natural leather apparel in store / current offer
COMPANIES = [
    {
        "name": "Ochnik",
        "emails": [
            "anna.boryn@ochnik.com",
            "b2b@ochnik.com",
            "daniel.karas@ochnik.com",
            "marketing@ochnik.com",
            "sekretariat@ochnik.com",
        ],
        "note": "Leather clothing specialist; kurtki skórzane, odzież skórzana, kożuchy (natural leather).",
        "website": "https://ochnik.com",
    },
    {
        "name": "Giacomo Conti",
        "emails": [
            "m.borowska@giacomo.pl",
            "produkcja@giacomo.pl",
            "sekretariat@giacomo.pl",
        ],
        "note": "Dedicated kurtki skórzane category; jackets in natural lamb/sheep leather.",
        "website": "https://giacomo.pl",
    },
    {
        "name": "Taranko",
        "emails": [
            "marta.paprota@taranko.com",
            "ola.czajkowska@taranko.com",
            "taranko@taranko.com",
        ],
        "note": "Natural leather and suede jackets in current offer (100% skóra).",
        "website": "https://taranko.com",
    },
    {
        "name": "Pawo",
        "emails": ["drekowska@pawo.pl"],
        "note": "Men's jackets in 100% lamb leather (Genuine Leather) in store.",
        "website": "https://pawo.pl / https://sklep.pawo.pl",
    },
    {
        "name": "VRG / Vistula",
        "emails": [
            "julia.szczelina@vrg.pl",
            "monika.nycz@vrg.pl",
        ],
        "note": "Vistula brand offers natural sheep/leather jackets in store.",
        "website": "https://vistula.pl (VRG S.A.)",
    },
    {
        "name": "Answear",
        "emails": ["marketing@answear.com"],
        "note": "Sells natural leather jackets, including Answear.LAB kurtka skórzana.",
        "website": "https://answear.com",
    },
    {
        "name": "Magda Butrym",
        "emails": [
            "pr@magdabutrym.com",
            "wholesale@magdabutrym.com",
        ],
        "note": "Designer leather jackets and coats (e.g. sheep leather) in collections/retail.",
        "website": "https://magdabutrym.com",
    },
    {
        "name": "Deni Cler",
        "emails": [
            "denicler@denicler.eu",
            "m.gasiorek-mosiolek@denicler.eu",
        ],
        "note": "Leather jackets (100% skóra) offered under Deni Cler Milano.",
        "website": "https://denicler.eu",
    },
    {
        "name": "Digel",
        "emails": ["digel@digel.pl"],
        "note": "Official Digel SS2026 collection introduces natural leather and suede outerwear (incl. suede jacket).",
        "website": "https://digel.pl",
    },
]


def build():
    doc = SimpleDocTemplate(
        str(OUT),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title="Leather apparel companies — Ptak Fashion emails",
        author="ptak research",
    )
    styles = getSampleStyleSheet()
    title = ParagraphStyle(
        "Title2",
        parent=styles["Title"],
        fontName="DejaVuBold",
        fontSize=16,
        leading=20,
        spaceAfter=6,
        alignment=TA_CENTER,
    )
    subtitle = ParagraphStyle(
        "Sub",
        parent=styles["Normal"],
        fontName="DejaVu",
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#333333"),
        alignment=TA_CENTER,
        spaceAfter=14,
    )
    body = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontName="DejaVu",
        fontSize=9,
        leading=12,
        alignment=TA_LEFT,
    )
    name_style = ParagraphStyle(
        "Name",
        parent=styles["Normal"],
        fontName="DejaVu",
        fontSize=11,
        leading=14,
        textColor=colors.HexColor("#111111"),
        spaceBefore=2,
        spaceAfter=2,
    )
    small = ParagraphStyle(
        "Small",
        parent=styles["Normal"],
        fontName="DejaVu",
        fontSize=8,
        leading=10,
        textColor=colors.HexColor("#444444"),
    )

    story = []
    story.append(Paragraph("Leather apparel companies", title))
    story.append(
        Paragraph(
            "Source: <i>maile_targi_ptakfashion.pdf</i> · Deduplicated · "
            "Only companies verified to offer leather apparel (clothing) in store/offer. "
            "Excluded: underwear/lingerie, socks, shirts-only, BHP/uniforms, "
            "eco-leather/faux-only, footwear/accessories-only, and brands with no "
            "clear natural leather clothing offer.",
            subtitle,
        )
    )
    story.append(
        Paragraph(
            f"<font name='DejaVuBold'>Qualified companies: {len(COMPANIES)}</font> "
            f"(from ~278 unique emails / ~200 company domains checked).",
            body,
        )
    )
    story.append(Spacer(1, 8))

    data = [
        [
            Paragraph("<font name='DejaVuBold' color='white'>#</font>", small),
            Paragraph("<font name='DejaVuBold' color='white'>Company</font>", small),
            Paragraph("<font name='DejaVuBold' color='white'>Email(s)</font>", small),
            Paragraph(
                "<font name='DejaVuBold' color='white'>Evidence summary</font>", small
            ),
        ]
    ]
    for i, c in enumerate(COMPANIES, 1):
        emails_html = "<br/>".join(c["emails"])
        data.append(
            [
                Paragraph(str(i), body),
                Paragraph(
                    f"<font name='DejaVuBold'>{c['name']}</font><br/>"
                    f"<font size='7'>{c['website']}</font>",
                    name_style,
                ),
                Paragraph(emails_html, body),
                Paragraph(c["note"], small),
            ]
        )

    table = Table(data, colWidths=[8 * mm, 36 * mm, 62 * mm, 69 * mm], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f2937")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cccccc")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f7f7f7")]),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(table)
    story.append(Spacer(1, 12))
    story.append(
        Paragraph(
            "<font name='DejaVuBold'>Notes</font><br/>"
            "• Company names derived from email domains / known brand names.<br/>"
            "• Duplicate emails across the source PDF were merged per company.<br/>"
            "• Personal free-mail addresses without a clear company identity were not listed.<br/>"
            "• Eco-leather / PU / imitation-only sellers were excluded even if they sell "
            "ramoneski-style jackets.",
            small,
        )
    )

    doc.build(story)
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    build()
