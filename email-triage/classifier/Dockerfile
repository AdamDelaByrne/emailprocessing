# Ryan McCone - 40403535
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN groupadd --gid 10001 app \
 && useradd --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY --chown=app:app app/ ./app/

USER app
EXPOSE 8000
# The model artifact is NOT baked into the image: it is mounted read-only at /models.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
