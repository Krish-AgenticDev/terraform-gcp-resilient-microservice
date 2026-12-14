# 02 — Deterministic Container Build Pipeline

The [`Dockerfile`](../services/safety_microservice/Dockerfile) applies three production hardening conventions:

1. **Deterministic Dependency Layering**: Copies the pinned `uv` binary and `service-deps.txt` ahead of Python source modules so unchanged dependency layers stay cached across builds.
2. **Least-Privilege Runtime User**: Drops root ownership via `useradd --create-home --shell /bin/false nonroot_runner` before executing `gunicorn`.
3. **WSGI Production Server**: Serves `app.http_server:application` through Gunicorn on port `8080` rather than Flask's development server.
