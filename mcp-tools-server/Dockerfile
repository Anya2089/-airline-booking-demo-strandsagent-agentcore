FROM public.ecr.aws/docker/library/python:3.11-slim

WORKDIR /app

# 安装依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制代码
COPY mcp_server.py .

# 复制数据文件
COPY data/ ./data/

# 环境变量
ENV MCP_PORT=8080
ENV DATA_DIR=/app/data

EXPOSE 8080

CMD ["python", "mcp_server.py"]
