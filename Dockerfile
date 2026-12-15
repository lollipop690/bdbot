# BDBot: one Python service (TR-13). Builds for amd64 (laptop) and arm64 (Raspberry Pi).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

# Code only: .dockerignore keeps secrets, data/, runtime/, docs and tests out of the image.
COPY . .

# Run as a normal user, not root.
RUN useradd --create-home --uid 1000 bdbot && mkdir -p /app/data && chown bdbot:bdbot /app/data
USER bdbot

CMD ["python", "-m", "bot.main"]
