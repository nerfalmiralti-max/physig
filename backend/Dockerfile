FROM python:3.14-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 MPLBACKEND=Agg \
    MPLCONFIGDIR=/tmp/physiq-matplotlib OPENBLAS_NUM_THREADS=1 PORT=8000 PHYSIQ_UPLOAD_BUDGET=on
WORKDIR /app
COPY pyproject.toml requirements-win-py314.txt ./
COPY physiq ./physiq
COPY backend ./backend
# Reuse the four scientific versions measured in the local evaluation.
RUN grep -E '^(numpy|scipy|opencv-python-headless|matplotlib)==' requirements-win-py314.txt > /tmp/engine-constraints.txt \
    && pip install --no-cache-dir -c /tmp/engine-constraints.txt . -r backend/requirements.txt \
    && python -c "import cv2, scipy, backend.app; from physiq.tracker import BobDetector; from physiq.nut import NutDetector; BobDetector(); NutDetector()"
USER 65534:65534
EXPOSE 8000
CMD ["sh", "-c", "exec python -m uvicorn backend.app:app --host 0.0.0.0 --port \"$PORT\" --workers 1 --limit-concurrency 16 --no-access-log"]
