# Use a Python image with uv pre-installed
FROM ghcr.io/astral-sh/uv:python3.11-bookworm-slim

# Install the project into `/app`
WORKDIR /app

COPY pyproject.toml .
COPY .python-version .

RUN uv venv
RUN uv sync

COPY . .

# Set the entrypoint to bash for an interactive CLI
ENTRYPOINT ["bash"]