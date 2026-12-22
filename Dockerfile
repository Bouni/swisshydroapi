FROM ghcr.io/astral-sh/uv:0.13 AS uv

FROM python:3.15-slim-trixie AS builder

COPY --from=uv /uv /bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_DEV=1 \
    UV_PYTHON_DOWNLOADS=0

WORKDIR /app

RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --locked

COPY app/ /app/app/


FROM python:3.15-slim-trixie

ENV PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH"

# Debian security fixes; pip (with its vendored urllib3, setuptools, ...) is not needed at runtime
RUN apt-get update && apt-get -y upgrade && rm -rf /var/lib/apt/lists/* \
 && pip uninstall -y pip \
 && groupadd --system --gid 10001 app \
 && useradd --system --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app \
 && mkdir /data \
 && chown app:app /data

WORKDIR /app
COPY --from=builder /app /app

# Docker lets unprivileged users bind ports < 1024 inside the container network namespace
# (net.ipv4.ip_unprivileged_port_start=0), so port 80 keeps working without root
USER app

HEALTHCHECK --interval=1m --timeout=10s --start-period=2m \
  CMD ["python", "-m", "app.check"]

EXPOSE 80
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "80"]
