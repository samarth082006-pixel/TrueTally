FROM python:3.12-slim

# libgl/libglib: OpenCV. libgomp: Paddle and ONNX Runtime.
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# WITH_PADDLE=true adds PaddleOCR (slower and heavier; plan for 2 GB RAM). Without it RapidOCR runs the same
# PP-OCR models on ONNX Runtime in far less memory.
ARG WITH_PADDLE=false

WORKDIR /srv
COPY requirements.txt requirements-paddle.txt ./
RUN if [ "$WITH_PADDLE" = "true" ]; then pip install --no-cache-dir -r requirements-paddle.txt; \
    else pip install --no-cache-dir -r requirements.txt; fi

COPY app ./app
RUN useradd --create-home app && chown -R app /srv
USER app

ENV PYTHONUNBUFFERED=1 ENVIRONMENT=production
EXPOSE 8000
# One worker: rate limits and the OCR engine live in process memory.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers"]
