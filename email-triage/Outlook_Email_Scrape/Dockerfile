
# Ryan McCone - 40403535
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN groupadd --gid 10001 app \
 && useradd --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app \
 && mkdir -p /var/lib/ingestor \
 && chown app:app /var/lib/ingestor

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=app:app scrapetest.py queue_handler.py index.py run.py ./

USER app

#Harry Duncan - 40402546
EXPOSE 8000 8001

CMD ["python", "-u", "run.py"]
