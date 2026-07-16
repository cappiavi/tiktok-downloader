FROM python:3.12-slim

# ffmpeg is used by yt-dlp for some format handling / remuxing fallbacks
RUN apt-get update && apt-get install -y --no-install-recommends \
        ffmpeg \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p data/temp data/logs

ENV PYTHONUNBUFFERED=1

CMD ["python", "main.py"]
