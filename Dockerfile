FROM python:3.12-slim
WORKDIR /app
COPY --chmod=0644 agent.py bot.py ./
USER 10001:10001
CMD ["python", "-B", "bot.py"]
