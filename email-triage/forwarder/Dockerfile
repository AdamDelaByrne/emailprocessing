# Ryan McCone - 40403535
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY email_forwarder.py .

RUN useradd --create-home --uid 1000 appuser
USER appuser

EXPOSE 8080

# Checks its Entra credential and fetches token-signing keys at startup, then
# forwards referrals on behalf of the calling lecturer (On-Behalf-Of flow).
# All identity config (OUTLOOK_TENANT_ID, OUTLOOK_CLIENT_ID, the certificate
# key or client secret, SUPPORT_OFFICER_ADDRESS) is supplied at runtime; never
# bake keys or secrets into the image. The service is stateless, so running
# multiple workers is fine.
CMD ["uvicorn", "email_forwarder:app", "--host", "0.0.0.0", "--port", "8080"]
