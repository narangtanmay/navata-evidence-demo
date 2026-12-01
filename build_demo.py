from pathlib import Path
import base64
import hashlib
import json
import re

import pymupdf as pdf

root = Path(__file__).resolve().parent
docs = root / "documents"

def specimen(name, title, rows):
    target = docs / name
    with pdf.open() as doc:
        page = doc.new_page(width=595, height=842)
        page.insert_text((46, 52), "SYNTHETIC DEMO / KEIN ECHTER BELEG", fontsize=13, color=(.62,.23,.06))
        page.insert_text((46, 98), title, fontsize=24, fontname="hebo")
        page.insert_text((46, 128), "Testfall DFC-001  |  Abrechnungszeitraum März 2026", fontsize=12)
        for idx, (label, amount) in enumerate(rows):
            y = 193 + 32*idx
            page.draw_line((46, y-16), (548,y-16), color=(.83,.81,.77))
            page.insert_text((50, y), label, fontsize=13)
            page.insert_text((418, y), amount, fontsize=13)
        page.insert_text((46, 804), "Fiktive Daten ohne reale Person, Bankverbindung oder Arbeitgeber.", fontsize=10)
        doc.save(target)
    return target

def excerpt(path, page_idx, queries, clip):
    with pdf.open(path) as doc:
        page = doc[page_idx]
        matches = [page.search_for(q) for q in queries]
        assert all(len(m) == 1 for m in matches), (path, queries, matches)
        bounds = pdf.Rect(clip) if clip else pdf.Rect(
            min(m[0].x0 for m in matches)-6, min(m[0].y0 for m in matches)-6,
            max(m[0].x1 for m in matches)+6, max(m[0].y1 for m in matches)+6)
        for match in matches:
            page.add_highlight_annot(match[0])
        pix = page.get_pixmap(clip=bounds, matrix=pdf.Matrix(2,2))
        src = "data:image/png;base64," + base64.b64encode(pix.tobytes("png")).decode()
        return {"image":src,"file":path.name,"page":page_idx+1,
                "bounds":[list(m[0]) for m in matches],
                "sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
                "text":page.get_text(clip=bounds)}

def cents(text):
    number = re.search(r"[\d.]+,\d{2}", text)
    if not number:
        raise ValueError(text)
    return int(number[0].replace(".", "").replace(",", ""))

slip = specimen("DEMO_Gehaltsabrechnung.pdf", "Gehaltsabrechnung", [
    ("Nettoverdienst", "2.860,00 EUR"),
    ("Reisekostenerstattung", "380,00 EUR"),
    ("Auszahlungsbetrag", "3.240,00 EUR"),
])
statement = specimen("DEMO_Kontoauszug.pdf", "Kontoauszug", [
    ("30.03.2026  /  Gehalt", "2.860,00 EUR"),
    ("31.03.2026  /  Reisekosten", "380,00 EUR"),
])
policy = docs / "ING_Herauslagekriterien.pdf"
excerpts={
    "slip":excerpt(slip,0,["Nettoverdienst","Reisekostenerstattung","Auszahlungsbetrag"],[44,176,550,269]),
    "deposit":excerpt(statement,0,["30.03.2026  /  Gehalt","31.03.2026  /  Reisekosten"],[44,176,550,236]),
    "policy":excerpt(policy,4,["Lohnbestandteile wie Spesen und Tantiemen"],None),
}
amounts = [cents(line) for line in excerpts["slip"]["text"].splitlines() if "EUR" in line]
deposits = [cents(line) for line in excerpts["deposit"]["text"].splitlines() if "EUR" in line]
assert len(amounts) == 3 and len(deposits) == 2
record = {"case":"DFC-001","rule":"ING § 2.1.1 · 23.11.2026 / Nr. 45",
    "net":amounts[0],"reimbursement":amounts[1],"payout":amounts[2],
    "salaryDeposit":deposits[0],"expenseDeposit":deposits[1],"sources":excerpts}
shell = root/"demo.html"
(root/"index.html").write_text(shell.read_text().replace("__CASE_DATA__",json.dumps(record,ensure_ascii=False).replace("<","\\u003c")))

# Only the synthetic rows and public policy are needed by the live adapter.
fixture = {key: record[key] for key in ("case", "rule")}
fixture["rows"] = {key: value["text"] for key, value in excerpts.items()}
(root/"claude_fixture.json").write_text(json.dumps(fixture, ensure_ascii=False))
