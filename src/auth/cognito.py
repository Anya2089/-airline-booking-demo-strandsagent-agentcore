"""
Cognito 认证模块
用于 Web 前端用户登录
"""

import os
import boto3
import hmac
import hashlib
import base64
from typing import Optional, Dict
from loguru import logger


# Cognito 配置 - 从环境变量读取
COGNITO_REGION = os.getenv("AWS_REGION", "us-east-1")
COGNITO_USER_POOL_ID = os.getenv("RUNTIME_POOL_ID", "")
COGNITO_CLIENT_ID = os.getenv("RUNTIME_CLIENT_ID", "")
COGNITO_CLIENT_SECRET = os.getenv("RUNTIME_CLIENT_SECRET", "")


def get_cognito_client():
    """获取 Cognito 客户端"""
    return boto3.client('cognito-idp', region_name=COGNITO_REGION)


def calculate_secret_hash(username: str, client_id: str, client_secret: str) -> str:
    """计算 Cognito Secret Hash"""
    message = username + client_id
    dig = hmac.new(
        client_secret.encode('utf-8'),
        message.encode('utf-8'),
        hashlib.sha256
    ).digest()
    return base64.b64encode(dig).decode()


def authenticate_user(username: str, password: str) -> Optional[Dict]:
    """
    用户名密码认证
    
    Args:
        username: 用户名
        password: 密码
        
    Returns:
        认证结果，包含 access_token, id_token, refresh_token
    """
    if not COGNITO_CLIENT_ID:
        return {'error': 'Cognito client not configured'}
    
    client = get_cognito_client()
    
    try:
        auth_params = {
            'USERNAME': username,
            'PASSWORD': password,
        }
        
        if COGNITO_CLIENT_SECRET:
            auth_params['SECRET_HASH'] = calculate_secret_hash(
                username, COGNITO_CLIENT_ID, COGNITO_CLIENT_SECRET
            )
        
        response = client.initiate_auth(
            ClientId=COGNITO_CLIENT_ID,
            AuthFlow='USER_PASSWORD_AUTH',
            AuthParameters=auth_params
        )
        
        if 'AuthenticationResult' in response:
            result = response['AuthenticationResult']
            logger.info(f"✓ User {username} authenticated successfully")
            return {
                'access_token': result.get('AccessToken'),
                'id_token': result.get('IdToken'),
                'refresh_token': result.get('RefreshToken'),
                'expires_in': result.get('ExpiresIn'),
                'token_type': result.get('TokenType', 'Bearer')
            }
        elif 'ChallengeName' in response:
            logger.warning(f"Authentication challenge: {response['ChallengeName']}")
            return {
                'challenge': response['ChallengeName'],
                'session': response.get('Session'),
                'challenge_parameters': response.get('ChallengeParameters', {})
            }
            
    except client.exceptions.NotAuthorizedException:
        logger.error("Authentication failed: Invalid credentials")
        return {'error': 'Invalid username or password'}
    except client.exceptions.UserNotFoundException:
        logger.error("Authentication failed: User not found")
        return {'error': 'User not found'}
    except Exception as e:
        logger.error(f"Authentication failed: {e}")
        return {'error': str(e)}
    
    return None


def refresh_token(refresh_token_str: str) -> Optional[Dict]:
    """
    刷新 Token
    """
    if not COGNITO_CLIENT_ID:
        return {'error': 'Cognito client not configured'}
    
    client = get_cognito_client()
    
    try:
        auth_params = {
            'REFRESH_TOKEN': refresh_token_str,
        }
        
        response = client.initiate_auth(
            ClientId=COGNITO_CLIENT_ID,
            AuthFlow='REFRESH_TOKEN_AUTH',
            AuthParameters=auth_params
        )
        
        if 'AuthenticationResult' in response:
            result = response['AuthenticationResult']
            return {
                'access_token': result.get('AccessToken'),
                'id_token': result.get('IdToken'),
                'expires_in': result.get('ExpiresIn'),
                'token_type': result.get('TokenType', 'Bearer')
            }
            
    except Exception as e:
        logger.error(f"Token refresh failed: {e}")
        return {'error': str(e)}
    
    return None


def get_user_info(access_token: str) -> Optional[Dict]:
    """
    获取用户信息
    """
    client = get_cognito_client()
    
    try:
        response = client.get_user(AccessToken=access_token)
        
        user_info = {
            'username': response.get('Username'),
            'attributes': {}
        }
        
        for attr in response.get('UserAttributes', []):
            user_info['attributes'][attr['Name']] = attr['Value']
        
        return user_info
        
    except Exception as e:
        logger.error(f"Get user info failed: {e}")
        return None
