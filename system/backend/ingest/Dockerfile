# syntax=docker/dockerfile:1
# Build context = system/ (để lấy cả contracts/)
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 CONTRACTS_DIR=/app/contracts
WORKDIR /app
COPY backend/ingest/requirements.txt /app/requirements.txt
# Mạng có proxy chặn TLS: docker build --secret id=ca,src=<ca.crt> ... (không có thì bỏ qua)
RUN --mount=type=secret,id=ca,required=false \
    if [ -f /run/secrets/ca ]; then export PIP_CERT=/run/secrets/ca; fi; \
    pip install -r /app/requirements.txt
COPY contracts/ /app/contracts/
COPY backend/ingest/mec/ /app/mec/
COPY backend/tools/fakepub.py backend/tools/e2e_check.py /app/tools/
CMD ["python", "-m", "mec.service"]
