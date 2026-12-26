# The whole demo in one container: web app, API and a SQLite file. Sample data only, and it resets with the container.
#   docker build -f demo/Dockerfile -t scoute-demo . && docker run -p 3000:3000 scoute-demo
FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web .
ENV NEXT_PUBLIC_API_URL="" API_PROXY=http://127.0.0.1:8000 NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends libstdc++6 && rm -rf /var/lib/apt/lists/*
COPY --from=web /usr/local/bin/node /usr/local/bin/node
WORKDIR /app/engine
COPY engine/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY engine .
COPY --from=web /web/.next/standalone /app/web
COPY --from=web /web/.next/static /app/web/.next/static
COPY demo/start.sh /app/start.sh
RUN useradd --create-home scoute && chown scoute /app/engine
USER scoute
ENV PYTHONUNBUFFERED=1 ENVIRONMENT=production SCOUTE_DEMO=true NODE_ENV=production HOSTNAME=0.0.0.0 PORT=3000
EXPOSE 3000
CMD ["bash", "/app/start.sh"]
