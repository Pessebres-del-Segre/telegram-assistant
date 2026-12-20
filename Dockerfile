FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=secret,id=ca,target=/run/build-ca.pem,required=false \
    if [ -s /run/build-ca.pem ]; then \
      PIP_CERT=/run/build-ca.pem python -m pip install --no-cache-dir --only-binary=:all: -r requirements.txt; \
    else \
      python -m pip install --no-cache-dir --only-binary=:all: -r requirements.txt; \
    fi \
    && python -m pip check
COPY --chmod=0644 agent.py bot.py post.py ./
RUN mkdir -m 0755 /app/assets
COPY --chmod=0644 assets/Outfit.ttf assets/Outfit-OFL.txt assets/fons.png assets/superposicio.png assets/
USER 10001:10001
EXPOSE 10000
CMD ["python", "bot.py"]
