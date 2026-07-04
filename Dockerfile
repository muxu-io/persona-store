FROM python:3.12-slim

WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml poetry.lock /app/
COPY src /app/src

RUN pip install --no-cache-dir 'poetry>=2,<3' && \
    poetry config virtualenvs.create false && \
    poetry install --no-interaction --no-ansi --only main

RUN groupadd -g 10001 app && useradd -u 10001 -g 10001 -m -d /home/app app \
    && mkdir -p /data/media \
    && chown -R 10001:10001 /data/media /home/app
ENV HOME=/home/app

EXPOSE 7600
USER 10001:10001
CMD ["python", "-m", "persona_store"]
