#!/usr/bin/env python3
"""Extract, clean and de-duplicate e-mail addresses from the Ailpa / Wlochy files.

Output: two spreadsheets (Ailpa.xlsx, Wlochy.xlsx). Each has:
  - sheet "Emails"          -> unique, sorted, valid e-mails
  - sheet "Do sprawdzenia"  -> tokens that look like an e-mail but have no
                               proper domain/TLD (e.g. missing .com / .pl) or
                               are otherwise malformed, so they can be reviewed.
"""

import glob
import re

from openpyxl import load_workbook, Workbook
from openpyxl.styles import Border, Side, Font, PatternFill, Alignment
from docx import Document
from odf.opendocument import load as odf_load
from odf.table import Table, TableRow, TableCell
from odf.text import P


# ---------------------------------------------------------------------------
# 1. Read raw text out of every file, keeping ailpa / wlochy apart (by name).
# ---------------------------------------------------------------------------
def text_from_xlsx(path):
    parts = []
    wb = load_workbook(path, data_only=True)
    for ws in wb.worksheets:
        for row in ws.iter_rows(values_only=True):
            for cell in row:
                if cell is not None:
                    parts.append(str(cell))
    return "\n".join(parts)


def text_from_docx(path):
    parts = []
    doc = Document(path)
    for p in doc.paragraphs:
        parts.append(p.text)
    for t in doc.tables:
        for row in t.rows:
            for cell in row.cells:
                parts.append(cell.text)
    return "\n".join(parts)


def text_from_ods(path):
    parts = []
    doc = odf_load(path)
    for table in doc.spreadsheet.getElementsByType(Table):
        for row in table.getElementsByType(TableRow):
            for cell in row.getElementsByType(TableCell):
                parts.append("".join(str(p) for p in cell.getElementsByType(P)))
    return "\n".join(parts)


def read_file(path):
    low = path.lower()
    if low.endswith(".xlsx"):
        return text_from_xlsx(path)
    if low.endswith(".docx"):
        return text_from_docx(path)
    if low.endswith(".ods"):
        return text_from_ods(path)
    return ""


# ---------------------------------------------------------------------------
# 2. Clean text so glued / url-encoded e-mails can be separated.
# ---------------------------------------------------------------------------
# TLDs that show up in the data (used only to un-glue "foo.plbar@baz.pl").
GLUE_TLDS = (
    "com|pl|eu|de|ru|net|md|lv|sk|cz|ro|it|su|biz|info|org|online|"
    "fashion|moda|store|photo|gallery|expert|moscow|ws|home|waw|lublin|by|ua|fr|uk"
)
# Two e-mails glued with no separator look like "user@host.tldnext@host2.tld".
# Only split at a ".tld" that is part of a *domain* (i.e. an "@" precedes it in
# the same run) and is immediately followed by the start of another address.
# Anchoring on the leading "@" avoids false hits on a TLD that merely appears
# inside a local part (e.g. "pawel.czelusniak@aldi.pl" must stay intact).
GLUE_RE = re.compile(
    r"(@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.(?:" + GLUE_TLDS + r"))"
    r"(?=[A-Za-z0-9][A-Za-z0-9._%+\-]{0,40}@)"
)


def clean(text):
    text = text.replace("%20", " ")
    # normalise common separators / wrappers into spaces
    text = re.sub(r"[<>\"'()\[\]]", " ", text)
    text = GLUE_RE.sub(r"\1 ", text)
    return text


# ---------------------------------------------------------------------------
# 3. E-mail patterns.
# ---------------------------------------------------------------------------
# Full, valid e-mail (must end in a real .tld).
VALID_RE = re.compile(
    r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}"
)
# Loose "something@something" used to spot e-mails that are missing a domain.
LOOSE_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9._%+\-]*")


def normalise(addr):
    addr = addr.strip().strip(".,;:").lower()
    local, _, domain = addr.rpartition("@")
    local = local.strip(".")
    return f"{local}@{domain}" if local else addr


def extract(text):
    text = clean(text)

    valid = set()
    for m in VALID_RE.finditer(text):
        valid.add(normalise(m.group(0)))

    # Anything with an "@" that is NOT a clean valid e-mail -> needs review.
    suspicious = set()
    for m in LOOSE_RE.finditer(text):
        token = m.group(0).strip(".,;:")
        if not token or "@" not in token:
            continue
        if VALID_RE.fullmatch(token):
            continue  # it's a good, complete address
        # skip fragments that are actually the local-part left over next to a
        # valid address already captured (e.g. trailing after a matched email)
        suspicious.add(token.lower())

    return valid, suspicious


# ---------------------------------------------------------------------------
# 4. Build the two output spreadsheets.
# ---------------------------------------------------------------------------
def collect(keyword):
    files = [
        f
        for f in glob.glob("*.xlsx") + glob.glob("*.docx") + glob.glob("*.ods")
        if keyword in f.lower() and not f.startswith("Ailpa") and not f.startswith("Wlochy")
    ]
    all_text = "\n".join(read_file(f) for f in files)
    valid, suspicious = extract(all_text)
    return sorted(files), valid, suspicious


def domain_key(addr):
    """Sort by domain first so every address sharing a domain sits together
    (e.g. all @ccc.eu in one block), then by the local part."""
    local, _, domain = addr.rpartition("@")
    return (domain, local)


# Foreign (non-Polish) country-code / regional TLDs -> English mailing.
# .pl and generic gTLDs used by Polish firms (.com, .eu, .net, .store,
# .fashion, .pro, .shop, .info, .biz, .expert, .moda ...) stay in the Polish
# block, per the rule "Polish goes to .pl and .com".
ENGLISH_TLDS = {
    "ru", "su", "moscow", "cz", "de", "it", "ro", "sk", "lv", "md", "ua", "by",
    "fr", "uk", "lt", "ee", "es", "pt", "nl", "be", "ch", "at", "hu", "dk",
    "se", "no", "fi", "gr", "cn", "jp", "kz", "am", "ge", "az", "kg", "uz",
    "tj", "tm", "lu", "ie", "cy", "mt", "hr", "si", "rs", "ba", "mk", "bg",
    "tr", "il", "ae",
}


def is_english(addr):
    tld = addr.rpartition("@")[2].rsplit(".", 1)[-1]
    return tld in ENGLISH_TLDS


HEADER_FILL = PatternFill("solid", fgColor="D9E1F2")
SECTION_FILL = PatternFill("solid", fgColor="FCE4D6")
RU_SECTION_FILL = PatternFill("solid", fgColor="E2EFDA")
THICK_TOP = Border(top=Side(style="thick", color="C00000"))


def write_xlsx(out_path, valid, suspicious, source_files):
    wb = Workbook()
    ws = wb.active
    ws.title = "Emails"

    # header
    ws.append(["E-mail", "Domena"])
    for c in ws[1]:
        c.font = Font(bold=True)
        c.fill = HEADER_FILL

    other = sorted((a for a in valid if not is_english(a)), key=domain_key)
    ru = sorted((a for a in valid if is_english(a)), key=domain_key)

    def section(label, addrs, fill, top_border=False):
        row = ws.max_row + 1
        for col in (1, 2):
            cell = ws.cell(row=row, column=col)
            cell.fill = fill
            if top_border:
                cell.border = THICK_TOP
        cell = ws.cell(row=row, column=1, value=label)
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal="left")
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=2)
        for addr in addrs:
            ws.append([addr, addr.rpartition("@")[2]])

    section("POLSKI — .pl / .com / .eu i pozostale (mail po polsku)", other, SECTION_FILL)

    if ru:
        # thick red line + header divide the two language groups
        section(
            "ANGIELSKI — .ru / .cz i inne zagraniczne (mail po angielsku)",
            ru,
            RU_SECTION_FILL,
            top_border=True,
        )

    ws.column_dimensions["A"].width = 45
    ws.column_dimensions["B"].width = 28

    ws2 = wb.create_sheet("Do sprawdzenia")
    ws2.append(["Podejrzany wpis (brak domeny / .com / .pl lub błąd)"])
    for addr in sorted(suspicious):
        ws2.append([addr])
    ws2.column_dimensions["A"].width = 55

    ws3 = wb.create_sheet("Zrodla")
    ws3.append(["Pliki uzyte do wygenerowania tej listy"])
    for f in source_files:
        ws3.append([f])
    ws3.column_dimensions["A"].width = 55

    wb.save(out_path)


def main():
    for keyword, out in (("ailpa", "Ailpa.xlsx"), ("wlochy", "Wlochy.xlsx")):
        files, valid, suspicious = collect(keyword)
        write_xlsx(out, valid, suspicious, files)
        print(f"\n=== {out} ===")
        print(f"source files ({len(files)}): {files}")
        print(f"unique valid e-mails : {len(valid)}")
        print(f"needs review          : {len(suspicious)}")
        if suspicious:
            for s in sorted(suspicious):
                print("   review:", s)


if __name__ == "__main__":
    main()
