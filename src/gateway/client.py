"""
AgentCore Gateway MCP 客户端
通过 OAuth2 认证连接 Gateway，获取 MCP 工具
"""

import os
import httpx
from datetime import datetime, timedelta
from typing import Optional
from loguru import logger

try:
    from mcp.client.streamable_http import streamablehttp_client
    from strands.tools.mcp import MCPClient
    MCP_AVAILABLE = True
except ImportError:
    MCP_AVAILABLE = False
    logger.warning("MCP client not available. Install with: pip install mcp strands-agents")


# Gateway 配置 - 全部从环境变量读取，不要硬编码敏感信息
GATEWAY_MCP_URL = os.environ.get("GATEWAY_MCP_URL", "")
GATEWAY_CLIENT_ID = os.environ.get("GATEWAY_CLIENT_ID", "")
GATEWAY_CLIENT_SECRET = os.environ.get("GATEWAY_CLIENT_SECRET", "")
GATEWAY_TOKEN_ENDPOINT = os.environ.get("GATEWAY_TOKEN_ENDPOINT", "")
GATEWAY_SCOPE = os.environ.get("GATEWAY_SCOPE", "")

# Token 缓存
_token_cache = {
    "token": None,
    "expires_at": None
}


def get_oauth_token() -> str:
    """
    获取 OAuth2 访问令牌 (带缓存)
    
    Returns:
        访问令牌字符串
    """
    # 检查必要配置
    if not all([GATEWAY_CLIENT_ID, GATEWAY_CLIENT_SECRET, GATEWAY_TOKEN_ENDPOINT]):
        raise ValueError("Gateway OAuth configuration is incomplete. Check environment variables.")
    
    # 检查缓存的 token 是否有效
    if (_token_cache["token"] and 
        _token_cache["expires_at"] and 
        datetime.now() < _token_cache["expires_at"]):
        logger.debug("Using cached OAuth token")
        return _token_cache["token"]
    
    logger.info("Fetching new OAuth token from Cognito...")
    
    try:
        response = httpx.post(
            GATEWAY_TOKEN_ENDPOINT,
            data={
                "grant_type": "client_credentials",
                "client_id": GATEWAY_CLIENT_ID,
                "client_secret": GATEWAY_CLIENT_SECRET,
                "scope": GATEWAY_SCOPE
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=30.0
        )
        
        if response.status_code == 200:
            data = response.json()
            token = data["access_token"]
            
            # 缓存 token，提前 5 分钟过期
            expires_in = data.get("expires_in", 3600) - 300
            _token_cache["token"] = token
            _token_cache["expires_at"] = datetime.now() + timedelta(seconds=expires_in)
            
            logger.info("✓ OAuth token obtained successfully")
            return token
        else:
            logger.error(f"Failed to get OAuth token: {response.status_code}")
            raise Exception(f"OAuth token request failed: {response.status_code}")
            
    except Exception as e:
        logger.error(f"Error getting OAuth token: {e}")
        raise


def get_gateway_mcp_client() -> Optional["MCPClient"]:
    """
    获取配置好的 Gateway MCP 客户端
    
    Returns:
        MCPClient 实例，如果 MCP 不可用则返回 None
    """
    if not MCP_AVAILABLE:
        logger.warning("MCP client not available")
        return None
    
    if not GATEWAY_MCP_URL:
        logger.warning("GATEWAY_MCP_URL not configured")
        return None
    
    access_token = get_oauth_token()
    
    return MCPClient(
        lambda: streamablehttp_client(
            GATEWAY_MCP_URL,
            headers={"Authorization": f"Bearer {access_token}"}
        )
    )


def get_gateway_tools() -> list:
    """
    从 Gateway 获取所有可用工具
    
    Returns:
        工具列表
    """
    if not MCP_AVAILABLE:
        logger.warning("MCP not available, returning empty tools list")
        return []
    
    try:
        mcp_client = get_gateway_mcp_client()
        if mcp_client is None:
            return []
        
        with mcp_client:
            tools = mcp_client.list_tools_sync()
            logger.info(f"✓ Loaded {len(tools)} tools from Gateway")
            return tools
            
    except Exception as e:
        logger.error(f"Failed to get tools from Gateway: {e}")
        return []
