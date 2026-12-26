FROM python:3.13-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PLAYWRIGHT_BROWSERS_PATH=/opt/browsers
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# The browser is only needed for live marketplace data: docker build --build-arg LIVE_DATA=true
ARG LIVE_DATA=false
RUN if [ "$LIVE_DATA" = "true" ]; then scrapling install; fi
COPY . .
RUN useradd --create-home scoute && chown scoute /app
USER scoute
EXPOSE 8000
# Only the reverse proxy can reach this port, so its forwarded client address is trusted (rate limits need it).
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
