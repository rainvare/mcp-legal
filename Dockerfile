# Servidor remoto con los países que se indiquen en PAISES (se descargan al construir la imagen).
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml README.md ./
COPY mcp_legal ./mcp_legal
RUN pip install --no-cache-dir .
ARG PAISES="ar"
ENV MCP_LEGAL_DATOS=/datos
RUN mcp-legal descargar ${PAISES}
EXPOSE 8000
CMD ["mcp-legal", "mcp", "--http", "--host", "0.0.0.0", "--port", "8000"]
