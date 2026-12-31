"""Generate synthetic PDF fixtures for the two pilot manifests."""

from __future__ import annotations

import csv
import io
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfReader, PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "docs" / "fixtures"


def text_pdf(term: str) -> bytes:
    writer = PdfWriter()
    page = writer.add_blank_page(width=500, height=700)
    font = writer._add_object(
        DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
    )
    content = DecodedStreamObject()
    content.set_data(f"BT /F1 24 Tf 72 600 Td ({term}) Tj ET".encode("ascii"))
    page[NameObject("/Contents")] = writer._add_object(content)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def scanned_pdf(term: str) -> bytes:
    image = Image.new("RGB", (1240, 1754), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=72)
    draw.text((110, 210), term, fill="black", font=font)
    buffer = io.BytesIO()
    image.save(buffer, format="PDF", resolution=150)
    return buffer.getvalue()


def generate(manifest: str, kind: str) -> int:
    with (FIXTURES / manifest).open(newline="", encoding="utf-8") as source:
        rows = list(csv.DictReader(source))
    target = FIXTURES / "generated" / kind
    target.mkdir(parents=True, exist_ok=True)
    count = 0
    for row in rows:
        term = row["document_term"]
        if not term:
            continue
        if not term.isascii() or not term.isalnum() or not 3 <= len(term) <= 80:
            raise ValueError(f"Terme de document invalide : {row['external_reference']}")
        reference = row["external_reference"]
        if not reference.startswith("PIL-") or not all(
            character.isalnum() or character == "-" for character in reference
        ):
            raise ValueError("Référence de recette invalide")
        scan = row.get("document_kind") == "scan_fr"
        payload = scanned_pdf(term) if scan else text_pdf(term)
        extracted = PdfReader(io.BytesIO(payload)).pages[0].extract_text()
        if (term in extracted) == scan:
            raise RuntimeError(f"Couche texte inattendue : {reference}")
        (target / f"{reference}.pdf").write_bytes(payload)
        count += 1
    return count


def main() -> None:
    search = generate("search-pilot-manifest.csv", "search")
    sensitive = generate("confidentiality-pilot-manifest.csv", "confidentiality")
    generic = FIXTURES / "generated" / "PIL-GENERIC-SCAN.pdf"
    generic.write_bytes(text_pdf("DOCUMENTRECETTE"))
    print(
        f"PDF synthétiques préparés : recherche={search}, "
        f"confidentialité={sensitive}, scan générique=1"
    )


if __name__ == "__main__":
    main()
