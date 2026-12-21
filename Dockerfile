FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py manage.py ./
COPY templates/ ./templates/
COPY assets/ ./assets/
COPY private/people.json ./private/people.json
RUN mkdir -p /data
ENV TNA_DB_PATH=/data/auth.sqlite3
ENV TNA_COOKIE_SECURE=1
EXPOSE 8000
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
