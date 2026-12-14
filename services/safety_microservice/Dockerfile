FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.8.15 /uv /usr/local/bin/uv

WORKDIR /srv/classifier

COPY service-deps.txt .
RUN uv pip install --system --no-cache -r service-deps.txt

COPY app/ app/
COPY web/ web/

RUN useradd --create-home --shell /bin/false nonroot_runner
USER nonroot_runner

ENV PYTHONUNBUFFERED=1
EXPOSE 8080

CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "2", "--threads", "8", "--timeout", "30", "app.http_server:application"]
