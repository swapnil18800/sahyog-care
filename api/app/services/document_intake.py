"""Bounded private synthetic intake. These checks do not prove authenticity."""

import hashlib
import io
import logging
import os
import re
import socket
import struct
import subprocess
import tempfile
import warnings
from pathlib import Path

from pypdf import PdfReader

# Third-party parser diagnostics can include untrusted object representations.
logging.getLogger("pypdf").disabled = True

MAX_BYTES = 1_000_000
MAX_PAGES = 10
MAX_TEXT = 40_000
MAX_PIXELS = 12_000_000
ACTIVE_KEYS = {
    "/JavaScript",
    "/JS",
    "/OpenAction",
    "/AA",
    "/Launch",
    "/EmbeddedFiles",
    "/RichMedia",
    "/XFA",
    "/AcroForm",
}


class IntakeError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def integrity(raw, expected_hash, expected_size):
    if (
        not raw
        or len(raw) > MAX_BYTES
        or len(raw) != expected_size
        or hashlib.sha256(raw).hexdigest() != expected_hash
    ):
        raise IntakeError("type_or_integrity_mismatch")


def pdf(raw):
    if not raw.startswith(b"%PDF-") or not raw.rstrip().endswith(b"%%EOF"):
        raise IntakeError("invalid_pdf_structure")
    # Incremental revisions can be legitimate; they are outside this demo's
    # supported source-verification contract, not proof of forgery.
    if raw.count(b"%%EOF") != 1:
        raise IntakeError("pdf_revisions_require_original")
    try:
        reader = PdfReader(io.BytesIO(raw), strict=True)
        if reader.is_encrypted:
            raise IntakeError("encrypted_pdf_unsupported")
        if not 1 <= len(reader.pages) <= MAX_PAGES:
            raise IntakeError("document_page_limit")
        seen = set()

        def walk(obj, depth=0):
            if depth > 40 or len(seen) > 20_000:
                raise IntakeError("document_complexity_limit")
            ident = id(obj)
            if ident in seen:
                return
            seen.add(ident)
            if hasattr(obj, "get_object"):
                resolved = obj.get_object()
                if resolved is not obj:
                    walk(resolved, depth + 1)
                    return
            if isinstance(obj, dict):
                if (
                    str(obj.get("/Subtype")) == "/Image"
                    and int(obj.get("/Width", 0)) * int(obj.get("/Height", 0))
                    > MAX_PIXELS
                ):
                    raise IntakeError("image_pixel_limit")
                if ACTIVE_KEYS.intersection(str(k) for k in obj):
                    raise IntakeError("active_pdf_content_blocked")
                for value in obj.values():
                    walk(value, depth + 1)
            elif isinstance(obj, (list, tuple)):
                for value in obj:
                    walk(value, depth + 1)

        walk(reader.trailer)
        for page in reader.pages:
            contents = page.get_contents()
            if contents and len(contents.get_data()) > 2_000_000:
                raise IntakeError("document_complexity_limit")
        return reader
    except IntakeError:
        raise
    except Exception:
        raise IntakeError("invalid_pdf_structure") from None


def image(raw, mime):
    from PIL import Image

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            im = Image.open(io.BytesIO(raw))
            wanted = {"image/png": "PNG", "image/jpeg": "JPEG"}.get(mime)
            if im.format != wanted or getattr(im, "n_frames", 1) != 1:
                raise IntakeError("image_type_mismatch")
            if im.width * im.height > MAX_PIXELS:
                raise IntakeError("image_pixel_limit")
            im.verify()
        # Trailing archive/script bytes are not supported even if a decoder
        # tolerates them. Metadata is never treated as proof of authenticity.
        if mime == "image/jpeg" and not raw.rstrip().endswith(b"\xff\xd9"):
            raise IntakeError("image_trailing_content")
        if mime == "image/png" and not raw.endswith(b"\x00\x00\x00\x00IEND\xaeB`\x82"):
            raise IntakeError("image_trailing_content")
    except IntakeError:
        raise
    except Exception:
        raise IntakeError("invalid_image_structure") from None


def structure(raw, mime):
    if mime == "application/pdf":
        pdf(raw)
    elif mime in {"image/png", "image/jpeg"}:
        image(raw, mime)
    else:
        raise IntakeError("unsupported_document_type")


def scan(raw):
    """ClamD INSTREAM; unavailable/unknown never counts as clean."""
    host = os.getenv("DOCUMENT_SCANNER_HOST", "clamav")
    try:
        port = int(os.getenv("DOCUMENT_SCANNER_PORT", "3310"))
        with socket.create_connection((host, port), timeout=5) as conn:
            conn.settimeout(15)
            conn.sendall(b"zINSTREAM\x00")
            for offset in range(0, len(raw), 65536):
                part = raw[offset : offset + 65536]
                conn.sendall(struct.pack("!I", len(part)) + part)
            conn.sendall(struct.pack("!I", 0))
            result = bytearray()
            while len(result) < 2048:
                part = conn.recv(2048 - len(result))
                if not part:
                    break
                result.extend(part)
                if b"\x00" in part or b"\n" in part:
                    break
        # Do not log signature names or arbitrary scanner response strings.
        value = bytes(result).strip(b"\x00\r\n")
        if value == b"stream: OK":
            return "clean"
        if value.endswith(b" FOUND"):
            return "blocked"
    except (OSError, ValueError):
        pass
    return "unavailable"


def _ocr(raw):
    try:
        with tempfile.TemporaryDirectory(prefix="sahyog-ocr-") as folder:
            source = Path(folder) / "input.png"
            source.write_bytes(raw)
            source.chmod(0o600)
            result = subprocess.run(
                ["tesseract", str(source), "stdout", "--psm", "6"],
                capture_output=True,
                timeout=15,
                check=False,
            )
            if result.returncode:
                raise IntakeError("ocr_needs_review")
            text = result.stdout.decode("utf-8", errors="replace").strip()
            if len(text) > MAX_TEXT:
                raise IntakeError("document_text_limit")
            return text
    except (FileNotFoundError, subprocess.TimeoutExpired):
        raise IntakeError("ocr_unavailable") from None


def _render_pdf(raw, number):
    try:
        with tempfile.TemporaryDirectory(prefix="sahyog-render-") as folder:
            source = Path(folder) / "input.pdf"
            target = Path(folder) / "page"
            source.write_bytes(raw)
            source.chmod(0o600)
            result = subprocess.run(
                [
                    "pdftoppm",
                    "-f",
                    str(number),
                    "-singlefile",
                    "-scale-to",
                    "1600",
                    "-r",
                    "110",
                    "-png",
                    str(source),
                    str(target),
                ],
                capture_output=True,
                timeout=15,
                check=False,
            )
            rendered = target.with_suffix(".png")
            if (
                result.returncode
                or not rendered.is_file()
                or rendered.stat().st_size > 4_000_000
            ):
                raise IntakeError("pdf_render_needs_review")
            return rendered.read_bytes()
    except (FileNotFoundError, subprocess.TimeoutExpired):
        raise IntakeError("ocr_unavailable") from None


def extracted_pages(raw, mime):
    """Local extraction only after gates; scans use bounded Poppler + Tesseract."""
    if mime == "application/pdf":
        reader = pdf(raw)
        pages = []
        for number, page in enumerate(reader.pages, 1):
            text = (page.extract_text() or "").strip()
            if not text:
                text = _ocr(_render_pdf(raw, number))
            if len(text) > MAX_TEXT:
                raise IntakeError("document_text_limit")
            pages.append({"page_number": number, "visible_text": text})
    else:
        image(raw, mime)
        pages = [{"page_number": 1, "visible_text": _ocr(raw)}]
    if not any(p["visible_text"] for p in pages):
        raise IntakeError("no_readable_text")
    if sum(len(p["visible_text"]) for p in pages) > MAX_TEXT:
        raise IntakeError("document_text_limit")
    return pages


def preview_images(raw, mime):
    """Bounded metadata-free PNG previews; no active original file is served."""
    import base64
    from PIL import Image

    source_images = (
        [_render_pdf(raw, i + 1) for i in range(len(pdf(raw).pages))]
        if mime == "application/pdf"
        else [raw]
    )
    previews, total = [], 0
    for number, item in enumerate(source_images, 1):
        with Image.open(io.BytesIO(item)) as im:
            im.thumbnail((1400, 1400))
            out = io.BytesIO()
            im.convert("RGB").save(out, format="PNG", optimize=True)
            value = out.getvalue()
        total += len(value)
        if total > 2_000_000:
            raise IntakeError("document_preview_limit")
        previews.append(
            {
                "page": number,
                "image_data_url": "data:image/png;base64,"
                + base64.b64encode(value).decode("ascii"),
            }
        )
    return previews


def factual_answer(document_id, question, pages):
    """Select verbatim relevant lines; never generate unsupported medical prose."""
    q = question.casefold().strip().rstrip("?")
    if re.search(
        r"\b(?:should|dose|dosage|taking|take|purpose|treat\w*|diagnos\w*|safe|substitut\w*|stop|start|continue|increase|decrease|side effects?|interact\w*)\b",
        q,
    ):
        return {"action": "clinician_handoff", "answer": None, "citations": []}
    categories = [
        (
            r"\b(?:medicine|medicines|medication|medications|drug|drugs|strength)\b",
            r"(?:medicine|medication|metformin|amlodipine|levothyroxine|cetirizine|tablet|capsule|\bmg\b|\bmcg\b)",
        ),
        (
            r"\b(?:doctor|clinician|prescriber|physician|signed|signature|who prescribed)\b",
            r"(?:doctor|clinician|prescriber|\bdr[. ]|signature)",
        ),
        (r"\b(?:date|when|visit)\b", r"(?:date|visit|\b20\d\d[-/]\d\d[-/]\d\d\b)"),
        (r"\b(?:patient|patient name)\b", r"(?:patient|name:)"),
        (r"\b(?:status|encounter)\b", r"source encounter status"),
        (r"\b(?:follow.?up|next|return)\b", r"(?:follow.?up|next visit|return|review)"),
        (r"\b(?:summari[sz]e|summary|details)\b", r"."),
        (r"\b(?:clinic|hospital|facility)\b", r"(?:clinic|hospital|facility)"),
    ]
    matching = [pattern for intent, pattern in categories if re.search(intent, q)]
    # A phrase explicitly quoted in the question may retrieve that exact source
    # line, but arbitrary keywords never authorize an invented explanation.
    quoted = re.findall(r'["“]([^"”]{3,80})["”]', question)
    citations = []
    for page in pages:
        text = page["text"]
        for match in re.finditer(r"[^\r\n]+", text):
            line = match.group().strip()
            if not line:
                continue
            if any(re.search(pattern, line, re.I) for pattern in matching) or any(
                value.casefold() in line.casefold() for value in quoted
            ):
                if len(line) > 500:
                    continue
                start = match.start() + len(match.group()) - len(match.group().lstrip())
                citations.append(
                    {
                        "document_id": document_id,
                        "page": page["page"],
                        "start": start,
                        "end": start + len(line),
                        "quote": line,
                    }
                )
                if len(citations) == 5:
                    break
        if len(citations) == 5:
            break
    if not citations:
        return {"action": "insufficient_evidence", "answer": None, "citations": []}
    return {
        "action": "answer_with_citations",
        "answer": "\n".join(c["quote"] for c in citations),
        "citations": citations,
    }
