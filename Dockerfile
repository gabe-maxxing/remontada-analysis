FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg fonts-dejavu-core fonts-dejavu-extra && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml LIBRARY.md ./
COPY src/remontada/ ./src/remontada/
RUN --mount=type=secret,id=pip_ca if [ -f /run/secrets/pip_ca ]; then export PIP_CERT=/run/secrets/pip_ca; fi && python -m pip install --no-cache-dir . && useradd --create-home player
RUN mkdir -p /work && chown player:player /work
USER player
WORKDIR /work
ENTRYPOINT ["remontada"]
CMD ["--help"]
