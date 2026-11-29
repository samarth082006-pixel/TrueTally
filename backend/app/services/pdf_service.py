"""File checks and PDF reading. Everything is verified from bytes, never from the file name."""
import io
import threading

import pypdfium2 as pdfium
from PIL import Image, ImageOps

from app.config import get_settings
from app.utils.errors import ApiError

Image.MAX_IMAGE_PIXELS = 50_000_000
EXTENSIONS = {"image/jpeg": "jpg", "image/png": "png", "application/pdf": "pdf"}
_pdfium = threading.Lock()  # PDFium is not thread-safe


def sniff(data: bytes) -> str | None:
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    return None


def validate_upload(data: bytes, declared: str | None) -> str:
    s = get_settings()
    if not data:
        raise ApiError(422, "empty_file", "That file is empty. Choose another one.")
    if len(data) > s.max_upload_mb * 1024 * 1024:
        raise ApiError(413, "file_too_large", f"Files can be up to {s.max_upload_mb} MB.")
    mime = sniff(data)
    declared = {"image/jpg": "image/jpeg"}.get(declared or "", declared)
    if mime is None or (declared not in (None, "", "application/octet-stream") and declared != mime):
        raise ApiError(415, "unsupported_file", "Upload a JPG, PNG or PDF file.")
    if mime == "application/pdf":
        try:
            with _pdfium:
                pdf = pdfium.PdfDocument(data)
                pages = len(pdf)
                pdf.close()
        except pdfium.PdfiumError:
            raise ApiError(422, "unreadable_pdf", "This PDF is damaged or password-protected. Upload an unlocked copy.")
        if pages > s.max_pdf_pages:
            raise ApiError(422, "too_many_pages", f"PDFs can have up to {s.max_pdf_pages} pages.")
    else:
        try:
            Image.open(io.BytesIO(data)).verify()
        except Exception:
            raise ApiError(422, "unreadable_image", "This image is damaged. Upload another copy.")
    return mime


def pdf_text(data: bytes) -> str:
    """Text layer of a digital PDF. Empty for scans."""
    with _pdfium:
        pdf = pdfium.PdfDocument(data)
        try:
            out = []
            for page in pdf:
                tp = page.get_textpage()
                # Rebuild visual rows: PDF text order often splits label and value.
                boxes = []
                for i in range(tp.count_rects()):
                    left, bottom, right, top = tp.get_rect(i)
                    t = tp.get_text_bounded(left, bottom, right, top).strip()
                    if t:
                        boxes.append((left, -top, right, -bottom, " ".join(t.split())))
                out.append(rows_to_text(boxes))
            return "\n".join(out).strip()
        finally:
            pdf.close()


def images(data: bytes, mime: str) -> list[Image.Image]:
    if mime != "application/pdf":
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
        img.thumbnail((2400, 2400))
        return [img]
    with _pdfium:
        pdf = pdfium.PdfDocument(data)
        try:
            return [p.render(scale=min(2.2, 2400 / max(p.get_size()))).to_pil().convert("RGB") for p in pdf]
        finally:
            pdf.close()


def rows_to_text(boxes: list[tuple[float, float, float, float, str]]) -> str:
    """Group (x0, y0, x1, y1, text) boxes into rows so 'Total ..... 499' stays on one line."""
    rows: list[list] = []
    for b in sorted(boxes, key=lambda b: (b[1] + b[3]) / 2):
        mid, height = (b[1] + b[3]) / 2, max(1.0, b[3] - b[1])
        if rows:
            last = rows[-1]
            row_mid = sum((x[1] + x[3]) / 2 for x in last) / len(last)
            if abs(mid - row_mid) < 0.5 * min(height, max(x[3] - x[1] for x in last)):
                last.append(b)
                continue
        rows.append([b])
    lines = []
    for row in rows:
        seen, parts = set(), []
        for b in sorted(row, key=lambda b: b[0]):
            if (b[4], round(b[0])) not in seen:
                seen.add((b[4], round(b[0])))
                parts.append(b[4])
        lines.append("  ".join(parts))
    return "\n".join(lines)
