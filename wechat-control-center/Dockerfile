FROM ghcr.io/thisnick/agent-wechat-native@sha256:f586ede5e93dec61da5c1139aa36c3562e498dfa86e5232410bbcb13f3c5adb0 AS wx
FROM python:3.14-slim-bookworm
COPY --from=wx /usr/local/bin/wx /usr/local/bin/wx
WORKDIR /app
COPY deploy/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && mkdir -p data/worker && chown -R 10001:10001 data
ENV WC_WORKER=/app/data/worker WC_TOKEN=/run/secrets/wx.token PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 TZ=Asia/Shanghai
COPY deploy/group.py /app/group.py
COPY *.py /app/
COPY static /app/static
USER 10001:10001
CMD ["python","entry.py"]
