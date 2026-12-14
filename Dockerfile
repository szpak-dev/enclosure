FROM python:3.14-slim-trixie AS dependencies
ENV UV_CACHE_DIR=/tmp/uv-cache UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/tmp/uv-cache \
    pip install --no-cache-dir uv && uv sync --frozen --no-dev --no-install-project

FROM dependencies AS application
COPY manage.py ./
COPY src/ src/
RUN .venv/bin/python manage.py collectstatic --noinput --skip-checks

FROM node:24.17.0-slim AS renderer
WORKDIR /opt/enclosure-renderer
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm PUPPETEER_SKIP_DOWNLOAD=true npm ci

FROM ruby:4.0.7-slim-trixie AS ruby
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential \
    && gem install prism --version 1.9.0 --no-document \
    && rm -rf /var/lib/apt/lists/*

FROM python:3.14-slim-trixie AS runtime
ENV PATH="/opt/enclosure-renderer/node_modules/.bin:/app/.venv/bin:$PATH" PUPPETEER_CACHE_DIR="/opt/puppeteer" HOME="/home/enclosure" XDG_CONFIG_HOME="/tmp/.chromium" XDG_CACHE_HOME="/tmp/.chromium" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 VIRTUAL_ENV="/app/.venv" PYTHONPATH="/app/src:/app"
ENV GEM_HOME="/usr/local/bundle"
COPY --from=ruby /usr/local/bin/ruby /usr/local/bin/ruby
COPY --from=ruby /usr/local/lib/libruby.so* /usr/local/lib/
COPY --from=ruby /usr/local/lib/ruby /usr/local/lib/ruby
COPY --from=ruby /usr/local/bundle /usr/local/bundle
COPY --from=renderer /usr/local/bin/node /usr/local/bin/node
COPY --from=renderer /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s /usr/local/lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
    && ln -s /usr/local/lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx
COPY --from=renderer /opt/enclosure-renderer /opt/enclosure-renderer
WORKDIR /opt/enclosure-renderer
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates dumb-init unzip \
        php-cli openjdk-21-jre-headless libyaml-0-2 libgmp10 libffi8 \
    && ldconfig \
    && npx puppeteer browsers install --install-deps \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 enclosure \
    && useradd --uid 10001 --gid 10001 --create-home --shell /usr/sbin/nologin enclosure \
    && mkdir -p /var/cache/enclosure/health /var/cache/enclosure/modwire /var/cache/enclosure/png /var/backups/enclosure/diagrams \
    && chown -R 10001:10001 /var/cache/enclosure /var/backups/enclosure
WORKDIR /app
COPY --from=dependencies /app/.venv /app/.venv
RUN python -m mermaiden.cli renderer-setup --prefix /opt/enclosure-renderer
COPY --chown=10001:10001 --from=application /app/src /app/src
COPY --chown=10001:10001 --from=application /app/.dev/static /app/.dev/static
COPY manage.py README.md LICENSE pyproject.toml uv.lock ./
ARG ENCLOSURE_RUNTIME_VERSION=0.0.0+dev
ENV ENCLOSURE_RUNTIME_VERSION="$ENCLOSURE_RUNTIME_VERSION"
USER enclosure
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 CMD python -c "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/health/?format=json', timeout=4).read()"
ENTRYPOINT ["dumb-init", "--"]
CMD ["gunicorn", "enclosure.core.asgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--worker-class", "uvicorn_worker.UvicornWorker", "--access-logfile", "-", "--error-logfile", "-"]
