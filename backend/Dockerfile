FROM python:3.14-slim

WORKDIR /app/backend

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Train the local models on first build/run if artifacts are missing
# (datasets are public domain and downloaded during training).
ENV AI_PROVIDER=local
EXPOSE 8001

CMD ["sh", "-c", "if [ ! -f ml/artifacts/narrative_ngram.json ]; then python ml/download_datasets.py && python ml/train_markov.py && python ml/train_scorer.py; fi && uvicorn app.main:app --host 0.0.0.0 --port 8001"]
