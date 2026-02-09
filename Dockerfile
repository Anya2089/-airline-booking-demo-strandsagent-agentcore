# AgentCore Runtime Dockerfile - Uses Gateway MCP Tools + Memory Session Manager
FROM ghcr.io/astral-sh/uv:python3.10-bookworm-slim

WORKDIR /app

# Environment variables - 基础配置
ENV UV_SYSTEM_PYTHON=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_NO_PROGRESS=1 \
    PYTHONUNBUFFERED=1 \
    DOCKER_CONTAINER=1

# AWS 配置 - 从环境变量注入，不要硬编码
# AWS_REGION, MODEL_ID 等在部署时通过环境变量设置

# Copy requirements and install dependencies
COPY requirements.txt .
RUN uv pip install -r requirements.txt
RUN uv pip install aws-opentelemetry-distro==0.12.2

# Create non-root user
RUN useradd -m -u 1000 bedrock_agentcore
USER bedrock_agentcore

EXPOSE 9000
EXPOSE 8000
EXPOSE 8080

# Copy application code
COPY src/agent/ ./src/agent/
COPY src/auth/ ./src/auth/
COPY src/data_layer/ ./src/data_layer/
COPY src/gateway/ ./src/gateway/
COPY src/policy/ ./src/policy/
COPY src/utils/ ./src/utils/
COPY src/__init__.py ./src/
COPY data/ ./data/
COPY agent_with_gateway.py .

# Set Python path
ENV PYTHONPATH=/app

# Run with OpenTelemetry instrumentation
CMD ["opentelemetry-instrument", "python", "-m", "agent_with_gateway"]
