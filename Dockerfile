FROM node:20-bookworm-slim AS claude-cli
RUN npm install -g @anthropic-ai/claude-code

FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
        curl ca-certificates nodejs npm \
    && rm -rf /var/lib/apt/lists/*
RUN npm install -g @anthropic-ai/claude-code

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

ENV PORT=3000
EXPOSE 3000

CMD ["python", "bot.py"]
