import hashlib
import io
import re
import socket
import subprocess
import tempfile
import uuid
from collections.abc import Iterable
from pathlib import Path
from typing import Protocol

import boto3
from pypdf import PdfReader

from app.config import Settings, get_settings

OCR_MIME_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png",
    "image/tiff",
}
ALLOWED_MIME_TYPES = OCR_MIME_TYPES | {
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


class StorageBackend(Protocol):
    def put(self, key: str, content: bytes, mime_type: str) -> None: ...

    def presigned_get_url(self, key: str, expires_in: int) -> str: ...

    def get(self, key: str) -> bytes: ...


class S3ObjectStorage:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = boto3.client(
            "s3",
            endpoint_url=settings.storage_endpoint_url,
            region_name=settings.storage_region,
            aws_access_key_id=settings.storage_access_key,
            aws_secret_access_key=settings.storage_secret_key,
        )

    def put(self, key: str, content: bytes, mime_type: str) -> None:
        self.client.put_object(
            Bucket=self.settings.storage_bucket,
            Key=key,
            Body=content,
            ContentType=mime_type,
            ServerSideEncryption="AES256",
        )

    def presigned_get_url(self, key: str, expires_in: int) -> str:
        return self.client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.settings.storage_bucket, "Key": key},
            ExpiresIn=expires_in,
        )

    def get(self, key: str) -> bytes:
        response = self.client.get_object(Bucket=self.settings.storage_bucket, Key=key)
        return response["Body"].read()


def get_storage() -> StorageBackend:
    return S3ObjectStorage(get_settings())


class ClamAVScanner:
    def __init__(self, settings: Settings):
        self.settings = settings

    def scan(self, content: bytes) -> tuple[bool, str | None]:
        if not self.settings.clamav_enabled:
            return True, None
        try:
            with socket.create_connection(
                (self.settings.clamav_host, self.settings.clamav_port), timeout=10
            ) as connection:
                connection.sendall(b"zINSTREAM\0")
                for chunk in _chunks(content, 1024 * 1024):
                    connection.sendall(len(chunk).to_bytes(4, "big") + chunk)
                connection.sendall((0).to_bytes(4, "big"))
                response = bytearray()
                while len(response) < 4096 and b"\0" not in response:
                    chunk = connection.recv(4096 - len(response))
                    if not chunk:
                        break
                    response.extend(chunk)
        except OSError as exc:
            return False, f"ClamAV indisponible: {exc.__class__.__name__}"
        if response == b"stream: OK\0":
            return True, None
        return False, "Fichier détecté comme suspect par ClamAV"


def _chunks(content: bytes, size: int) -> Iterable[bytes]:
    for position in range(0, len(content), size):
        yield content[position : position + size]


def validate_file(filename: str, mime_type: str, content: bytes, max_bytes: int) -> None:
    if len(content) > max_bytes:
        raise ValueError("Fichier trop volumineux")
    if mime_type not in ALLOWED_MIME_TYPES:
        raise ValueError("Type de fichier non autorisé")
    suffix = Path(filename).suffix.lower()
    expected_suffixes = {
        "application/pdf": {".pdf"},
        "image/jpeg": {".jpg", ".jpeg"},
        "image/png": {".png"},
        "image/tiff": {".tif", ".tiff"},
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document": {".docx"},
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": {".xlsx"},
    }
    if suffix not in expected_suffixes[mime_type]:
        raise ValueError("L’extension ne correspond pas au type MIME déclaré")
    signatures = {
        ".pdf": content.startswith(b"%PDF-"),
        ".png": content.startswith(b"\x89PNG\r\n\x1a\n"),
        ".jpg": content.startswith(b"\xff\xd8\xff"),
        ".jpeg": content.startswith(b"\xff\xd8\xff"),
        ".tif": content.startswith((b"II*\x00", b"MM\x00*")),
        ".tiff": content.startswith((b"II*\x00", b"MM\x00*")),
        ".docx": content.startswith(b"PK\x03\x04"),
        ".xlsx": content.startswith(b"PK\x03\x04"),
    }
    if suffix not in signatures or not signatures[suffix]:
        raise ValueError("La signature binaire ne correspond pas au fichier déclaré")


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def normalize_text(text: str) -> str:
    text = text.replace("ـ", "")
    text = re.sub(r"[\u064B-\u065F\u0670]", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def extract_text(filename: str, mime_type: str, content: bytes, languages: str) -> str:
    if mime_type == "application/pdf":
        reader = PdfReader(io.BytesIO(content))
        pages = [page.extract_text() or "" for page in reader.pages]
        if pages and all(page.strip() for page in pages):
            return "\n".join(pages).strip()
        return _ocr_pdf(content, languages, pages)
    if mime_type.startswith("image/"):
        return _ocr_image(content, Path(filename).suffix, languages)
    return ""


def _ocr_image(content: bytes, suffix: str, languages: str) -> str:
    with tempfile.TemporaryDirectory(prefix="sysgec-ocr-") as directory:
        source = Path(directory) / f"source{suffix}"
        source.write_bytes(content)
        result = subprocess.run(
            ["tesseract", str(source), "stdout", "-l", languages],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        if result.returncode != 0:
            raise RuntimeError("Échec Tesseract")
        return result.stdout.strip()


def _merge_ocr_text(sidecar: str, native_pages: list[str]) -> str:
    # OCRmyPDF collapses each consecutive run of skipped pages into one marker.
    pages: list[str] = []
    for text in sidecar.split("\f"):
        marker = re.fullmatch(r"\[OCR skipped on page\(s\) (\d+)(?:-(\d+))?\]", text)
        if marker:
            start = int(marker[1])
            end = int(marker[2] or marker[1])
            if start != len(pages) + 1 or not start <= end <= len(native_pages):
                raise RuntimeError("Plage de pages OCR incohérente")
            pages.extend(native_pages[start - 1 : end])
        else:
            pages.append(text.strip())
    if len(pages) != len(native_pages):
        raise RuntimeError("Nombre de pages OCR incohérent")
    return "\n".join(pages).strip()


def _ocr_pdf(content: bytes, languages: str, native_pages: list[str]) -> str:
    with tempfile.TemporaryDirectory(prefix="sysgec-ocr-") as directory:
        source = Path(directory) / "source.pdf"
        output = Path(directory) / "ocr.pdf"
        sidecar = Path(directory) / "ocr.txt"
        source.write_bytes(content)
        result = subprocess.run(
            [
                "ocrmypdf",
                "--skip-text",
                "--deskew",
                "--sidecar",
                str(sidecar),
                "-l",
                languages,
                str(source),
                str(output),
            ],
            capture_output=True,
            text=True,
            timeout=300,
            check=False,
        )
        if result.returncode != 0:
            raise RuntimeError("Échec OCRmyPDF")
        # Re-reading the PDF text layer can reverse Arabic letters within words.
        return _merge_ocr_text(sidecar.read_text(encoding="utf-8"), native_pages)


def document_key(correspondence_id: uuid.UUID, document_id: uuid.UUID, filename: str) -> str:
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", Path(filename).name)
    return f"correspondences/{correspondence_id}/documents/{document_id}/{safe_name}"
