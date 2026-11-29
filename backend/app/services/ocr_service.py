"""Document -> text. PDF text layer, then PaddleOCR, then RapidOCR (the same PP-OCR
models on ONNX Runtime, which fits small servers and covers a Paddle failure)."""
import importlib.util
import logging
import os
import threading
from dataclasses import dataclass

from app.config import get_settings
from app.services import pdf_service

log = logging.getLogger("truetally")
_lock = threading.Lock()
_engines: dict = {}


class OcrError(Exception):
    pass


@dataclass
class OcrResult:
    text: str
    engine: str
    pages: int


def _paddle(img):
    import numpy as np
    if "paddle" not in _engines:
        os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
        from paddleocr import PaddleOCR
        _engines["paddle"] = PaddleOCR(
            text_detection_model_name="PP-OCRv5_mobile_det", text_recognition_model_name="en_PP-OCRv5_mobile_rec",
            use_doc_orientation_classify=False, use_doc_unwarping=False, use_textline_orientation=False,
            enable_mkldnn=False)
    out = []
    for page in _engines["paddle"].predict(np.asarray(img)[:, :, ::-1]):
        for box, text, score in zip(page["rec_boxes"], page["rec_texts"], page["rec_scores"], strict=True):
            if score > 0.5 and text.strip():
                x0, y0, x1, y1 = (float(v) for v in box)
                out.append((x0, y0, x1, y1, text.strip()))
    return out


def _rapid(img):
    import numpy as np
    if "rapid" not in _engines:
        from rapidocr import RapidOCR
        _engines["rapid"] = RapidOCR(params={"Global.log_level": "error"})
    r = _engines["rapid"](np.asarray(img)[:, :, ::-1])
    out = []
    if r.boxes is None:
        return out
    for box, text, score in zip(r.boxes, r.txts, r.scores, strict=True):
        if score > 0.5 and text.strip():
            xs, ys = [float(p[0]) for p in box], [float(p[1]) for p in box]
            out.append((min(xs), min(ys), max(xs), max(ys), text.strip()))
    return out


RUNNERS = {"paddle": ("paddleocr", _paddle, "PaddleOCR"), "rapid": ("rapidocr", _rapid, "RapidOCR")}


def available() -> list[str]:
    choice = get_settings().ocr_engine
    order = ["paddle", "rapid"] if choice == "auto" else [choice] + [e for e in RUNNERS if e != choice]
    return [e for e in order if e in RUNNERS and importlib.util.find_spec(RUNNERS[e][0])]


def read(data: bytes, mime: str) -> OcrResult:
    """Blocking; call in a worker thread."""
    if mime == "application/pdf":
        try:
            text = pdf_service.pdf_text(data)
        except Exception:
            text = ""
        if len("".join(text.split())) >= 40:
            return OcrResult(text, "PDF text layer", text.count("\f") + 1)
    try:
        pages = pdf_service.images(data, mime)
    except Exception:
        raise OcrError("The file couldn't be opened as an image.")
    ran = False
    for name in available():
        _, run, label = RUNNERS[name]
        try:
            with _lock:
                text = "\n".join(pdf_service.rows_to_text(run(p)) for p in pages).strip()
            ran = True
        except Exception as e:
            log.warning("ocr engine %s failed: %s", name, type(e).__name__)
            continue
        if len("".join(text.split())) >= 10:
            return OcrResult(text, label, len(pages))
    if not ran:
        raise OcrError("Text recognition isn't available on the server right now.")
    raise OcrError("No readable text was found. Try a sharper, well-lit photo of the whole receipt.")
