from unittest.mock import MagicMock

import pytest
from app.config import Settings
from app.document_services import ClamAVScanner


@pytest.mark.parametrize(
    ("chunks", "clean"),
    [
        ([b"stream: OK\0"], True),
        ([b"stream: ", b"OK", b"\0"], True),
        ([b"stream: Test-Malware FOUND\0"], False),
        ([b"INSTREAM size limit exceeded. ERROR\0"], False),
        ([b"stream: OK", b""], False),
        ([b"unexpected: OK\0"], False),
    ],
)
def test_clamav_scan_requires_a_complete_success_response(monkeypatch, chunks, clean):
    connection = MagicMock()
    connection.__enter__.return_value = connection
    connection.recv.side_effect = chunks
    monkeypatch.setattr(
        "app.document_services.socket.create_connection", lambda *args, **kwargs: connection
    )

    result, failure_reason = ClamAVScanner(Settings(clamav_enabled=True)).scan(b"document")

    assert result is clean
    assert (failure_reason is None) is clean


@pytest.mark.parametrize(
    ("pages", "uses_ocr"),
    [(["Page 1", "Page 2"], False), (["Page 1", "  "], True), (["", ""], True)],
)
def test_pdf_extraction_checks_every_page(monkeypatch, pages, uses_ocr):
    from app import document_services

    reader = MagicMock()
    reader.pages = [MagicMock(extract_text=MagicMock(return_value=text)) for text in pages]
    monkeypatch.setattr(document_services, "PdfReader", lambda source: reader)
    ocr = MagicMock(return_value="Page 1\nPage 2")
    monkeypatch.setattr(document_services, "_ocr_pdf", ocr)
    result = document_services.extract_text("scan.pdf", "application/pdf", b"%PDF", "fra+ara")
    assert result == "Page 1\nPage 2"
    if uses_ocr:
        ocr.assert_called_once_with(b"%PDF", "fra+ara", pages)
    else:
        ocr.assert_not_called()


def test_ocr_preserves_arabic_word_order_and_native_page_ranges():
    from app.document_services import _merge_ocr_text, normalize_text

    result = _merge_ocr_text(
        "[OCR skipped on page(s) 1-2]\fالكُتُب المدرسية\n\f[OCR skipped on page(s) 4]",
        ["Objet", "Annexe", "", "Fin"],
    )
    assert result == "Objet\nAnnexe\nالكُتُب المدرسية\nFin"
    assert normalize_text(result) == "Objet Annexe الكتب المدرسية Fin"


@pytest.mark.parametrize(
    "sidecar",
    ["incomplet", "[OCR skipped on page(s) 2]", "[OCR skipped on page(s) 1-3]"],
)
def test_ocr_rejects_unreliable_page_mapping(sidecar):
    from app.document_services import _merge_ocr_text

    with pytest.raises(RuntimeError):
        _merge_ocr_text(sidecar, ["Page 1", ""])
