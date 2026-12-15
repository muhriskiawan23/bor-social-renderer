FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg espeak fonts-lato && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY runner.py render_campaign.py web_runner.py ./
COPY assets ./assets
RUN useradd --system --uid 10001 renderer
USER renderer
ENTRYPOINT ["python", "web_runner.py"]
