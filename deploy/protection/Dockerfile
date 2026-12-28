FROM python:3.12-slim
ARG PROTECT_SEMANTIC=0
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1
WORKDIR /opt/forgedan
RUN apt-get update && apt-get install -y --no-install-recommends git gh ca-certificates && apt-get clean
COPY pyproject.toml README.md LICENSE ./
COPY forgedan ./forgedan
COPY schemas ./schemas
COPY docs/protection-openapi.json docs/platform2-openapi.json ./docs/
RUN if [ "$PROTECT_SEMANTIC" = "1" ]; then python -m pip install ".[protect,protect-semantic]"; else python -m pip install ".[protect]"; fi \
    && groupadd -g 10001 forgedan && useradd -r -u 10001 -g 10001 -d /data forgedan && mkdir /data && chown 10001:10001 /data
USER 10001:10001
ENV FORGEDAN_PROTECT_DB=/data/receipts.sqlite3
VOLUME ["/data"]
WORKDIR /data
EXPOSE 8765
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8765/api/v1/health', timeout=3).close()"
ENTRYPOINT ["forgedan-protect", "serve", "--host", "0.0.0.0", "--port", "8765"]
