FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY triggerai triggerai
COPY api api
COPY frontend frontend
RUN useradd --create-home triggerai && mkdir /state && chown triggerai /state
USER triggerai
ENV TRIGGERAI_DB=/state/triggerai.db
EXPOSE 8002
CMD ["uvicorn","api.main:app","--host","0.0.0.0","--port","8002"]
