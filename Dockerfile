# ADM-Pro — ảnh container chạy được trên mọi nơi có Docker (Render, Railway, Fly.io, VPS, Cloud Run, Azure…)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    MPLCONFIGDIR=/tmp/mpl \
    PORT=8000 \
    ADMPRO_ENV=production \
    ADMPRO_DB=/data/admpro.db

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY admpro ./admpro
COPY public ./public

RUN useradd --system --uid 10001 --no-create-home app \
 && mkdir -p /data && chown -R app:app /app /data
VOLUME /data
USER app

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/api/health' % os.environ.get('PORT','8000'), timeout=4)"

# Tính toán nặng CPU (numpy/scipy): ít worker, nhiều thread; PORT do nền tảng cấp.
CMD ["sh", "-c", "exec gunicorn admpro.wsgi:app --bind 0.0.0.0:${PORT} --workers ${WEB_CONCURRENCY:-2} --threads 4 --timeout 120 --access-logfile -"]
