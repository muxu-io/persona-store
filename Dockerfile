FROM python:3.12-slim

WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml poetry.lock /app/
COPY src /app/src

RUN pip install --no-cache-dir 'poetry>=2,<3' && \
    poetry config virtualenvs.create false && \
    poetry install --no-interaction --no-ansi --only main

EXPOSE 7600
CMD ["python", "-m", "persona_store"]
