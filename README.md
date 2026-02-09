# Airline Customer Service Agent Demo

基于 AWS Bedrock AgentCore 的航空客服智能代理系统演示。

## 项目架构

```
┌─────────────────────────────────────────────────────────────────┐
│                        Web Demo (Streamlit)                      │
│                         web_demo.py                              │
└─────────────────────────────────────────────────────────────────┘
                                │
                                │ HTTP + JWT Auth
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                    AgentCore Runtime                             │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │              Agent (agent_with_gateway.py)                  ││
│  │  • Strands Agent Framework                                  ││
│  │  • Claude 3.5 Sonnet Model                                  ││
│  │  • System Prompt (src/agent/system_prompt.py)               ││
│  └─────────────────────────────────────────────────────────────┘│
│                                │                                 │
│                                │ MCP Protocol                    │
│                                ▼                                 │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │              AgentCore Gateway                              ││
│  │  • Policy Engine (3 Policies)                               ││
│  │  • OAuth2 Authentication                                    ││
│  └─────────────────────────────────────────────────────────────┘│
│                                │                                 │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │              AgentCore Memory                               ││
│  │  • Short-Term Memory (STM)                                  ││
│  │  • Long-Term Memory (LTM)                                   ││
│  └─────────────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────────┘
                                │
                                │ MCP Protocol
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                    MCP Tools Server (ECS)                        │
│                  mcp-tools-server/mcp_server.py                  │
│                      16 Business Tools                           │
└─────────────────────────────────────────────────────────────────┘
```

## 目录结构

```
demo2customer/
├── agent_with_gateway.py      # AgentCore Runtime 入口
├── web_demo.py                # Streamlit Web 界面
├── Dockerfile                 # Runtime 容器构建
├── requirements.txt           # Python 依赖
├── .env.example              # 环境变量模板
├── .gitignore                # Git 忽略配置
├── README.md                 # 项目说明
├── src/
│   ├── agent/
│   │   └── system_prompt.py  # Agent 系统提示词
│   ├── auth/
│   │   └── cognito.py        # Cognito 用户认证
│   ├── gateway/
│   │   └── client.py         # Gateway MCP 客户端
│   ├── data_layer/
│   │   └── data_loader.py    # 数据加载器
│   └── utils/
│       └── logger.py         # 日志配置
├── data/
│   ├── users.json            # 用户测试数据 (5 用户)
│   ├── reservations.json     # 订单测试数据 (5 订单)
│   └── flights.json          # 航班测试数据 (19 航班)
├── mcp-tools-server/
│   ├── mcp_server.py         # MCP 工具服务器 (16 个工具)
│   ├── Dockerfile            # MCP Server 容器
│   ├── requirements.txt      # MCP Server 依赖
│   └── data/                 # MCP Server 数据副本
└── docs/
    ├── QUICKSTART.md         # 快速开始指南
    └── ARCHITECTURE.md       # 架构说明
```

## 文件说明

| 文件 | 功能 |
|------|------|
| `agent_with_gateway.py` | AgentCore Runtime 入口，创建 Agent、集成 Memory、连接 Gateway |
| `web_demo.py` | Streamlit Web 界面，用户登录、聊天、测试场景 |
| `Dockerfile` | Runtime 容器构建，部署到 AgentCore |
| `src/agent/system_prompt.py` | Agent 系统提示词，定义角色、行为、工具使用 |
| `src/auth/cognito.py` | Cognito 用户认证，Web Demo 登录用 |
| `src/gateway/client.py` | Gateway MCP 客户端，OAuth2 认证、工具加载 |
| `src/data_layer/data_loader.py` | 数据加载器，Web Demo 侧边栏显示测试数据 |
| `src/utils/logger.py` | 日志配置，loguru 初始化 |
| `mcp-tools-server/mcp_server.py` | MCP 工具服务器，16 个业务工具实现 |
| `docs/QUICKSTART.md` | 快速开始指南，部署步骤 |
| `docs/ARCHITECTURE.md` | 架构说明，系统设计 |

## 核心功能

### 1. 业务场景

| 场景 | 描述 | Policy |
|------|------|--------|
| Scenario A | 航班取消全额退款 (IROP) | Gateway 自动放行 |
| Scenario B | 高额退款人工审批 | Gateway 拦截 > $1000 |
| Scenario C | 会员改签费豁免 | Gateway 检查会员等级 |
| Scenario D | 审批状态查询 | Memory 记忆功能 |
| Scenario E | 偏好记忆预订 | LTM 长期记忆 |

### 2. 工具列表 (16个)

| 类别 | 工具 |
|------|------|
| 身份验证 | verify_customer, get_loyalty_tier |
| 航班查询 | get_flight_status, search_flights |
| 退款处理 | calculate_refund, process_refund, full_refund |
| 订单改签 | get_reservation_details, calculate_change_cost, waive_change_fee, update_booking, process_change_payment |
| 审批流程 | submit_manual_approval, check_approval_status, approve_ticket |
| 预订 | book_flight |

### 3. Policy 规则

- **Policy 1**: 高额退款保护 - 金额 > $1000 需人工审批
- **Policy 2**: IROP 全额退款 - 航班取消自动放行全额退款
- **Policy 3**: 会员费用豁免 - Gold/Platinum 会员免改签费

### 4. Memory 功能

- **STM (短期记忆)**: 同一会话内的上下文记忆
- **LTM (长期记忆)**: 跨会话的用户偏好记忆

## 快速开始

详见 [docs/QUICKSTART.md](docs/QUICKSTART.md)

## 测试数据

| PNR | 用户 | 场景 |
|-----|------|------|
| ABC123 | John Smith | 航班取消退款 |
| XYZ789 | Emily Johnson | 高额退款审批 |
| DEF456 | Michael Williams | 会员改签 |

## 技术栈

- **Agent Framework**: Strands Agents SDK
- **LLM**: Claude 3.5 Sonnet (via Bedrock)
- **Runtime**: AWS Bedrock AgentCore
- **Tools**: MCP Protocol
- **Policy**: AgentCore Gateway
- **Memory**: AgentCore Memory
- **Auth**: Amazon Cognito
- **Web UI**: Streamlit
