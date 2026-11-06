FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 MPLCONFIGDIR=/app/logs/matplotlib
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt && useradd --uid 10001 --create-home healthscout
COPY backend ./backend
COPY frontend ./frontend
COPY scripts ./scripts
COPY main.py ./
COPY data/india_catalog.sqlite ./data/india_catalog.sqlite
COPY data/official_hospitals.json ./data/official_hospitals.json
COPY data/mock_portals ./data/mock_portals
COPY data/licenses ./data/licenses
RUN mkdir -p /app/state /app/logs && chown -R healthscout:healthscout /app
USER healthscout
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=3)"
CMD ["python","-m","uvicorn","backend.main:app","--host","0.0.0.0","--port","8000","--workers","1"]
