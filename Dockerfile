FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=secret,id=ca,target=/etc/ssl/certs/ca-certificates.crt pip install --no-cache-dir --only-binary=:all: -r requirements.txt
COPY --chmod=0644 agent.py bot.py post.py ./
COPY --chmod=0755 assets/ assets/
USER 10001:10001
CMD ["python", "-B", "bot.py"]
