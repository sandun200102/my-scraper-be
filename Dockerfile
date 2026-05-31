FROM python:3.11-slim

RUN apt-get update && apt-get install -y wget curl gnupg unzip chromium chromium-driver --no-install-recommends && apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV PYTHONUNBUFFERED=1
ENV CHROME_BIN=/usr/bin/chromium
ENV CHROMEDRIVER_PATH=/usr/bin/chromedriver

CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--timeout", "120", "api.index:app"]
