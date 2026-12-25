FROM python:3.12-slim

ARG TOOLBOX_VERSION=1.19.0

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TOOLBOX_URL=http://127.0.0.1:5000 \
    DWELLGUARD_DATA_DIR=/app/data \
    PORT=8080

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates \
    && curl -fsSL -o /usr/local/bin/toolbox \
       "https://storage.googleapis.com/mcp-toolbox-for-databases/v${TOOLBOX_VERSION}/linux/amd64/toolbox" \
    && chmod +x /usr/local/bin/toolbox \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY app /app/app
COPY dwellguard_agent /app/dwellguard_agent
COPY toolbox /app/toolbox
COPY data /app/data
COPY policy /app/policy
COPY .streamlit /app/.streamlit
# Rebuild the deterministic SQLite snapshot inside the image. data/*.db and
# data/csv/ are gitignored, so a deploy from a clean clone is fully reproducible.
RUN python3 /app/data/generate_dwellguard_data.py --as-of 2026-12-25
COPY entrypoint.sh /app/entrypoint.sh
RUN chmod +x /app/entrypoint.sh

EXPOSE 8080

ENTRYPOINT ["/app/entrypoint.sh"]
