FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir pytest
WORKDIR /app
COPY app/ /app/
