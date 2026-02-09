"""
AgentCore Runtime 入口文件 - 使用 Gateway MCP 工具
航空客服 Agent - 部署到 AWS Bedrock AgentCore
"""

import os
from datetime import datetime
from loguru import logger

from strands.agent import Agent
from strands.models import BedrockModel
from bedrock_agentcore import BedrockAgentCoreApp

from src.agent.system_prompt import AIRLINE_AGENT_SYSTEM_PROMPT
from src.gateway.client import get_gateway_mcp_client, MCP_AVAILABLE

# 尝试导入 AgentCore Memory Session Manager
try:
    from bedrock_agentcore.memory.integrations.strands.config import AgentCoreMemoryConfig
    from bedrock_agentcore.memory.integrations.strands.session_manager import AgentCoreMemorySessionManager
    MEMORY_AVAILABLE = True
except ImportError:
    MEMORY_AVAILABLE = False
    logger.warning("AgentCore Memory integration not available")


# 初始化 Bedrock 模型
model = BedrockModel(
    model_id=os.getenv("MODEL_ID", "us.anthropic.claude-3-5-sonnet-20241022-v2:0"),
    temperature=float(os.getenv("TEMPERATURE", "0.7")),
    max_tokens=int(os.getenv("MAX_TOKENS", "2048"))
)

# Memory 配置 - 从环境变量读取
MEMORY_ID = os.getenv("BEDROCK_AGENTCORE_MEMORY_ID", "")

# 跨 session 加载历史对话的配置
LOAD_PREVIOUS_SESSION = os.getenv("LOAD_PREVIOUS_SESSION", "true").lower() == "true"
MAX_PREVIOUS_EVENTS = int(os.getenv("MAX_PREVIOUS_EVENTS", "20"))
MAX_PREVIOUS_SESSIONS = int(os.getenv("MAX_PREVIOUS_SESSIONS", "1"))

# 创建 AgentCore App
app = BedrockAgentCoreApp()


def get_previous_session_history(actor_id: str, current_session_id: str) -> str:
    """
    获取用户前几个 session 的对话历史
    
    Args:
        actor_id: 用户 ID
        current_session_id: 当前 session ID（排除）
        
    Returns:
        格式化的历史对话字符串，用于注入到 prompt
    """
    if not LOAD_PREVIOUS_SESSION or not MEMORY_ID:
        return ""
    
    try:
        import boto3
        client = boto3.client('bedrock-agentcore', region_name=os.getenv("AWS_REGION", "us-east-1"))
        
        logger.info(f"Fetching previous sessions for actor: {actor_id[:20]}...")
        
        sessions_response = client.list_sessions(
            memoryId=MEMORY_ID,
            actorId=actor_id,
            maxResults=MAX_PREVIOUS_SESSIONS + 1
        )
        
        sessions = sessions_response.get('sessionSummaries', [])
        logger.info(f"Found {len(sessions)} sessions for actor")
        
        if not sessions:
            return ""
        
        previous_sessions = []
        for session in sessions:
            sid = session.get('sessionId', '')
            if sid and sid != current_session_id:
                previous_sessions.append(sid)
                if len(previous_sessions) >= MAX_PREVIOUS_SESSIONS:
                    break
        
        if not previous_sessions:
            return ""
        
        logger.info(f"Loading history from {len(previous_sessions)} previous session(s)")
        
        history_lines = ["<previous_session_history>"]
        history_lines.append("The following is the conversation history from the user's previous session(s):")
        history_lines.append("")
        
        total_events = 0
        for session_idx, previous_session_id in enumerate(previous_sessions):
            events_response = client.list_events(
                memoryId=MEMORY_ID,
                actorId=actor_id,
                sessionId=previous_session_id,
                maxResults=MAX_PREVIOUS_EVENTS
            )
            
            events = events_response.get('events', [])
            
            if not events:
                continue
            
            if len(previous_sessions) > 1:
                history_lines.append(f"--- Session {session_idx + 1} ---")
            
            for event in events:
                payload_list = event.get('payload', [])
                
                for payload_item in payload_list:
                    if 'conversational' in payload_item:
                        conv = payload_item['conversational']
                        role = conv.get('role', 'unknown')
                        content_obj = conv.get('content', {})
                        text = content_obj.get('text', '') if isinstance(content_obj, dict) else str(content_obj)
                        
                        if role == 'USER':
                            history_lines.append(f"User: {text}")
                        elif role == 'ASSISTANT':
                            history_lines.append(f"Agent: {text}")
            
            total_events += len(events)
            
            if len(previous_sessions) > 1:
                history_lines.append("")
        
        history_lines.append("")
        history_lines.append("Use this history to provide continuity if the user refers to previous conversations.")
        history_lines.append("</previous_session_history>")
        
        logger.info(f"✓ Loaded {total_events} events from {len(previous_sessions)} previous session(s)")
        
        return "\n".join(history_lines)
        
    except Exception as e:
        logger.warning(f"Failed to load previous session history: {e}")
        return ""


def extract_actor_id_from_context(context) -> str:
    """
    从 RequestContext 中提取 actor_id (用户 ID)
    JWT token 中的 'sub' claim 是用户的唯一标识符
    """
    from bedrock_agentcore.runtime import BedrockAgentCoreContext
    
    # 方法1: 从 BedrockAgentCoreContext 获取 request_headers
    try:
        request_headers = BedrockAgentCoreContext.get_request_headers()
        if request_headers:
            auth_header = request_headers.get('authorization', '') or request_headers.get('Authorization', '')
            if auth_header and auth_header.startswith('Bearer '):
                import base64
                import json
                token = auth_header[7:]
                parts = token.split('.')
                if len(parts) >= 2:
                    payload = parts[1]
                    payload += '=' * (4 - len(payload) % 4)
                    decoded = base64.urlsafe_b64decode(payload)
                    claims = json.loads(decoded)
                    actor_id = claims.get('sub') or claims.get('username')
                    if actor_id:
                        logger.info(f"✓ Extracted actor_id from JWT: {actor_id[:20]}...")
                        return actor_id
    except Exception as e:
        logger.warning(f"Failed to get headers from BedrockAgentCoreContext: {e}")
    
    # 方法2: 从 context.request_headers 获取
    if context and hasattr(context, 'request_headers') and context.request_headers:
        auth_header = context.request_headers.get('authorization', '') or context.request_headers.get('Authorization', '')
        if auth_header and auth_header.startswith('Bearer '):
            try:
                import base64
                import json
                token = auth_header[7:]
                parts = token.split('.')
                if len(parts) >= 2:
                    payload = parts[1]
                    payload += '=' * (4 - len(payload) % 4)
                    decoded = base64.urlsafe_b64decode(payload)
                    claims = json.loads(decoded)
                    actor_id = claims.get('sub') or claims.get('username')
                    if actor_id:
                        return actor_id
            except Exception as e:
                logger.warning(f"Failed to parse JWT from context: {e}")
    
    return "default_user"


def create_agent_with_memory(session_id: str, actor_id: str = "default_user", previous_session_history: str = ""):
    """
    创建带 Memory 的 Agent
    """
    logger.info(f"Creating agent - MCP_AVAILABLE: {MCP_AVAILABLE}")
    
    # 创建 Session Manager
    session_manager = None
    if MEMORY_AVAILABLE and session_id and MEMORY_ID:
        try:
            from bedrock_agentcore.memory.integrations.strands.config import RetrievalConfig
            
            retrieval_config = {
                f"/summaries/{actor_id}/{session_id}": RetrievalConfig(top_k=5, relevance_score=0.5),
                f"/preferences/{actor_id}": RetrievalConfig(top_k=5, relevance_score=0.7),
                f"/facts/{actor_id}": RetrievalConfig(top_k=10, relevance_score=0.3)
            }
            
            config = AgentCoreMemoryConfig(
                memory_id=MEMORY_ID,
                session_id=session_id,
                actor_id=actor_id,
                retrieval_config=retrieval_config
            )
            session_manager = AgentCoreMemorySessionManager(
                agentcore_memory_config=config,
                region_name=os.getenv("AWS_REGION", "us-east-1")
            )
            logger.info(f"✓ Created session manager for session: {session_id}, actor: {actor_id}")
        except Exception as e:
            logger.warning(f"Failed to create session manager: {e}")
    
    # 获取 Gateway MCP client
    tools = []
    if MCP_AVAILABLE:
        try:
            mcp_client = get_gateway_mcp_client()
            if mcp_client:
                tools = [mcp_client]
                logger.info("✓ MCP client created")
        except Exception as e:
            logger.error(f"Failed to create Gateway MCP client: {e}")
    
    # 构建增强的 system prompt
    enhanced_system_prompt = AIRLINE_AGENT_SYSTEM_PROMPT
    if previous_session_history:
        enhanced_system_prompt = f"{AIRLINE_AGENT_SYSTEM_PROMPT}\n\n{previous_session_history}"
    
    # 创建 Agent
    agent = Agent(
        model=model,
        system_prompt=enhanced_system_prompt,
        tools=tools,
        session_manager=session_manager,
        name="AirlineCustomerServiceAgent",
        description="Professional airline customer service agent"
    )
    
    return agent


@app.entrypoint
def invoke(payload: dict, context=None):
    """
    AgentCore Runtime 调用入口
    """
    from bedrock_agentcore.runtime import BedrockAgentCoreContext
    
    prompt = payload.get("prompt", "")
    
    if not prompt:
        return {"response": "Please provide your question or request."}
    
    # 获取 session_id
    session_id = None
    if context and hasattr(context, 'session_id'):
        session_id = context.session_id
    if not session_id:
        session_id = BedrockAgentCoreContext.get_session_id()
    if not session_id:
        session_id = payload.get("session_id")
    if not session_id:
        session_id = f"session_{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
    
    # 从 JWT token 中提取 actor_id
    actor_id = extract_actor_id_from_context(context)
    
    logger.info(f"Processing request - session: {session_id}, actor: {actor_id[:20] if len(actor_id) > 20 else actor_id}...")
    
    try:
        # 获取前一个 session 的对话历史
        previous_session_history = ""
        if LOAD_PREVIOUS_SESSION and actor_id != "default_user":
            previous_session_history = get_previous_session_history(actor_id, session_id)
        
        # 创建 Agent
        agent = create_agent_with_memory(
            session_id=session_id, 
            actor_id=actor_id,
            previous_session_history=previous_session_history
        )
        
        # 调用 Agent
        result = agent(prompt)
        
        # 提取响应文本
        if hasattr(result, 'output'):
            response = str(result.output)
        elif hasattr(result, 'text'):
            response = result.text
        else:
            response = str(result)
        
        logger.info(f"Response generated for session: {session_id}")
        return {"response": response, "session_id": session_id}
        
    except Exception as e:
        logger.error(f"Agent invocation failed: {e}")
        return {"response": f"Sorry, an error occurred: {str(e)}"}


if __name__ == "__main__":
    app.run()
