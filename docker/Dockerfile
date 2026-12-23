# The image that agent commands run in. Containers get no network, so install tools here.
# Build from the project folder: docker build -t myharness-sandbox docker
FROM python:3.14-slim
RUN pip install --no-cache-dir pytest==9.2.0 ruff==0.17.8
USER 1000:1000
WORKDIR /workspace
