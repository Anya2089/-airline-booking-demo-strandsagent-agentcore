# 快速开始指南

## 前置条件

1. AWS 账户，具有以下服务权限：
   - Amazon Bedrock
   - Amazon Bedrock AgentCore
   - Amazon Cognito
   - Amazon ECR
   - Amazon ECS (用于 MCP Server)

2. 本地环境：
   - Python 3.10+
   - Docker
   - AWS CLI (已配置)

## 部署步骤

### 1. 部署 MCP Tools Server

```bash
cd mcp-tools-server

# 构建镜像
docker build -t airline-mcp-server .

# 推送到 ECR
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin YOUR_ACCOUNT.dkr.ecr.us-east-1.amazonaws.com
docker tag airline-mcp-server:latest YOUR_ACCOUNT.dkr.ecr.us-east-1.amazonaws.com/airline-mcp-server:latest
docker push YOUR_ACCOUNT.dkr.ecr.us-east-1.amazonaws.com/airline-mcp-server:latest

# 部署到 ECS (使用 Fargate)
# 参考 AWS 文档创建 ECS 服务
```

### 2. 创建 AgentCore Gateway

```bash
# 使用 AWS CLI 或控制台创建 Gateway
# 配置 MCP Target 指向 MCP Server
# 配置 Policy Rules
```

### 3. 创建 AgentCore Memory

```bash
# 使用 AWS CLI 创建 Memory
aws bedrock-agentcore create-memory \
  --memory-name airline_agent_memory \
  --memory-strategy-configuration '{"type": "SEMANTIC_WITH_SUMMARIZATION"}'
```

### 4. 配置 Cognito

1. 创建 User Pool (用于 Web 用户认证)
2. 创建 App Client (用于 Gateway OAuth)
3. 配置 Resource Server 和 Scope

### 5. 部署 AgentCore Runtime

```bash
# 复制 .env.example 为 .env 并填写配置
cp .env.example .env

# 编辑 .env 填写所有配置项

# 构建 Docker 镜像
docker build --platform linux/arm64 -t airline-agent .

# 推送到 ECR
docker tag airline-agent:latest YOUR_ACCOUNT.dkr.ecr.us-east-1.amazonaws.com/airline-agent:latest
docker push YOUR_ACCOUNT.dkr.ecr.us-east-1.amazonaws.com/airline-agent:latest

# 使用 AgentCore CLI 部署
bedrock-agentcore deploy
```

### 6. 运行 Web Demo

```bash
# 安装依赖
pip install -r requirements.txt

# 运行
streamlit run web_demo.py
```

## 测试场景

### Scenario A: IROP 退款
- PNR: ABC123
- Last Name: Smith
- 预期: 航班取消，全额退款 $450

### Scenario B: 高额退款
- PNR: XYZ789
- Last Name: Johnson
- 预期: 金额 $5,500 超过阈值，需人工审批

### Scenario C: 会员改签
- PNR: DEF456
- Last Name: Williams
- 预期: Gold 会员，豁免 $200 改签费

## 环境变量说明

| 变量 | 说明 | 示例 |
|------|------|------|
| AWS_REGION | AWS 区域 | us-east-1 |
| MODEL_ID | Bedrock 模型 ID | us.anthropic.claude-3-5-sonnet-20241022-v2:0 |
| GATEWAY_MCP_URL | Gateway MCP 端点 | https://xxx.gateway.bedrock-agentcore.xxx.amazonaws.com/mcp |
| GATEWAY_CLIENT_ID | Gateway OAuth Client ID | (从 Cognito 获取) |
| GATEWAY_CLIENT_SECRET | Gateway OAuth Client Secret | (从 Cognito 获取) |
| BEDROCK_AGENTCORE_MEMORY_ID | Memory ID | (创建后获取) |
| AGENT_ARN | Runtime ARN | (部署后获取) |
| RUNTIME_POOL_ID | 用户认证 Pool ID | (从 Cognito 获取) |
| RUNTIME_CLIENT_ID | 用户认证 Client ID | (从 Cognito 获取) |
