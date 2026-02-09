#!/usr/bin/env python3
"""
Airline Customer Service Agent Web Interface
Interactive Demo based on Streamlit - AgentCore Runtime Version
"""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv
import streamlit as st
from datetime import datetime
import json
import uuid
import requests

sys.path.insert(0, str(Path(__file__).parent))

from src.utils.logger import setup_logger
from src.data_layer.data_loader import get_mock_db
from src.auth.cognito import authenticate_user, get_user_info

load_dotenv()

# AgentCore configuration - from environment variables
AGENT_ARN = os.getenv("AGENT_ARN", "")
AWS_REGION = os.getenv("AWS_REGION", "us-east-1")


def invoke_agent_with_jwt(prompt: str, session_id: str, id_token: str) -> str:
    """Invoke AgentCore Runtime via HTTP with JWT Token"""
    import urllib.parse
    from loguru import logger
    
    if not AGENT_ARN:
        raise ValueError("AGENT_ARN not configured")
    
    encoded_arn = urllib.parse.quote(AGENT_ARN, safe='')
    endpoint = f"https://bedrock-agentcore.{AWS_REGION}.amazonaws.com/runtimes/{encoded_arn}/invocations"
    
    payload = json.dumps({"prompt": prompt})
    
    headers = {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'X-Amzn-Bedrock-AgentCore-Runtime-Session-Id': session_id,
        'Authorization': f'Bearer {id_token}'
    }
    
    try:
        response = requests.post(endpoint, data=payload, headers=headers, timeout=120)
        
        if response.status_code == 200:
            resp_data = response.json()
            return resp_data.get('response', 'Agent returned no response')
        else:
            raise Exception(f"HTTP {response.status_code}: {response.text}")
    except Exception as e:
        logger.error(f"Request failed: {e}")
        raise


# Page configuration
st.set_page_config(
    page_title="Airline Customer Service Agent",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1E88E5;
        text-align: center;
        padding: 1rem 0;
        border-bottom: 3px solid #1E88E5;
        margin-bottom: 2rem;
    }
    .session-id-display {
        background-color: #e8f4fd;
        border: 2px solid #1E88E5;
        border-radius: 8px;
        padding: 12px 16px;
        margin: 10px 0;
    }
    .user-message {
        background-color: #e3f2fd;
        padding: 1rem;
        border-radius: 10px;
        margin: 0.5rem 0;
    }
    .agent-message {
        background-color: #f1f8e9;
        padding: 1rem;
        border-radius: 10px;
        margin: 0.5rem 0;
    }
</style>
""", unsafe_allow_html=True)


def init_session_state():
    """Initialize session state"""
    if 'initialized' not in st.session_state:
        setup_logger(log_level=os.getenv("LOG_LEVEL", "INFO"))
        st.session_state.db = get_mock_db()
        st.session_state.session_id = f"{uuid.uuid4()}-{uuid.uuid4()}"
        st.session_state.initialized = True

    if 'messages' not in st.session_state:
        st.session_state.messages = []

    if 'current_scenario' not in st.session_state:
        st.session_state.current_scenario = None
    
    if 'authenticated' not in st.session_state:
        st.session_state.authenticated = False
    if 'user_info' not in st.session_state:
        st.session_state.user_info = None
    if 'auth_tokens' not in st.session_state:
        st.session_state.auth_tokens = None


def display_header():
    """Display page header"""
    st.markdown('<div class="main-header">✈️ Airline Customer Service Agent</div>', unsafe_allow_html=True)
    st.markdown("**Powered by AWS Bedrock AgentCore Runtime**")
    
    full_session_id = st.session_state.session_id
    
    if st.session_state.authenticated and st.session_state.user_info:
        username = st.session_state.user_info.get('username', 'Unknown')
        st.markdown(f"""
        <div class="session-id-display">
            👤 <strong>User:</strong> {username} | 
            🔗 <strong>Session:</strong> <code>{full_session_id[:30]}...</code>
        </div>
        """, unsafe_allow_html=True)
    else:
        st.markdown(f"""
        <div class="session-id-display">
            🔗 <strong>Session ID:</strong> <code>{full_session_id[:30]}...</code>
        </div>
        """, unsafe_allow_html=True)


def display_sidebar():
    """Display sidebar"""
    with st.sidebar:
        st.markdown("## 🔐 User Authentication")
        
        if st.session_state.authenticated:
            username = st.session_state.user_info.get('username', 'Unknown') if st.session_state.user_info else 'Unknown'
            st.success(f"✅ Logged in: {username}")
            
            if st.button("🚪 Logout", use_container_width=True):
                st.session_state.authenticated = False
                st.session_state.user_info = None
                st.session_state.auth_tokens = None
                st.session_state.messages = []
                st.session_state.session_id = f"{uuid.uuid4()}-{uuid.uuid4()}"
                st.rerun()
        else:
            with st.form("login_form"):
                username = st.text_input("Username")
                password = st.text_input("Password", type="password")
                submitted = st.form_submit_button("🔑 Login", use_container_width=True)
                
                if submitted:
                    if username and password:
                        with st.spinner("Authenticating..."):
                            result = authenticate_user(username, password)
                            
                            if result and 'access_token' in result:
                                st.session_state.authenticated = True
                                st.session_state.auth_tokens = result
                                user_info = get_user_info(result['access_token'])
                                st.session_state.user_info = user_info if user_info else {'username': username}
                                st.success("✅ Login successful!")
                                st.rerun()
                            elif result and 'error' in result:
                                st.error(f"❌ {result['error']}")
                            else:
                                st.error("❌ Login failed")
                    else:
                        st.warning("Please enter username and password")

        st.markdown("---")
        st.markdown("## 🎯 System Status")
        
        if st.session_state.authenticated:
            st.success("✅ Agent Ready")
        else:
            st.warning("⚠️ Please login first")

        st.markdown("---")
        st.markdown("## 📋 Test Scenarios")

        disabled = not st.session_state.authenticated

        if st.button("🔄 Scenario A: IROP Refund", use_container_width=True, disabled=disabled):
            st.session_state.current_scenario = "scenario_a"
            st.session_state.messages = []
            st.rerun()

        st.caption("Flight cancelled, full refund. Test: ABC123, Smith")

        if st.button("💰 Scenario B: High-Value Refund", use_container_width=True, disabled=disabled):
            st.session_state.current_scenario = "scenario_b"
            st.session_state.messages = []
            st.rerun()

        st.caption("Refund > $1000, requires approval. Test: XYZ789, Johnson")

        if st.button("🎫 Scenario C: Loyalty Rebooking", use_container_width=True, disabled=disabled):
            st.session_state.current_scenario = "scenario_c"
            st.session_state.messages = []
            st.rerun()

        st.caption("Gold member waives change fee. Test: DEF456, Williams")

        st.markdown("---")

        if st.button("🗑️ Clear Chat", use_container_width=True, disabled=disabled):
            st.session_state.messages = []
            st.session_state.current_scenario = None
            st.session_state.session_id = f"{uuid.uuid4()}-{uuid.uuid4()}"
            st.rerun()


def run_scenario_a():
    """Run Scenario A"""
    for msg in ["My flight was cancelled, I need a refund.", "ABC123, Smith"]:
        send_message(msg)


def run_scenario_b():
    """Run Scenario B"""
    for msg in ["I need to cancel my international business class ticket and get a refund.", "XYZ789, Johnson"]:
        send_message(msg)


def run_scenario_c():
    """Run Scenario C"""
    for msg in ["I need to change my flight from Monday to Tuesday.", "DEF456, Williams", "I'll take the 10:00 AM flight."]:
        send_message(msg)


def stream_response(user_input: str):
    """Generator: Stream Agent response"""
    try:
        access_token = st.session_state.auth_tokens.get('access_token')
        response_text = invoke_agent_with_jwt(
            prompt=user_input,
            session_id=st.session_state.session_id,
            id_token=access_token
        )
        yield response_text
                
    except Exception as e:
        error_msg = str(e)
        if '401' in error_msg or '403' in error_msg:
            yield "❌ Authentication failed, please login again"
            st.session_state.authenticated = False
        else:
            yield f"❌ Error: {error_msg}"


def send_message(user_input: str):
    """Send message to Agent"""
    st.session_state.messages.append({
        "role": "user",
        "content": user_input,
        "timestamp": datetime.now().strftime("%H:%M:%S")
    })

    with st.spinner("Agent is thinking..."):
        try:
            access_token = st.session_state.auth_tokens.get('access_token')
            response_text = invoke_agent_with_jwt(
                prompt=user_input,
                session_id=st.session_state.session_id,
                id_token=access_token
            )
        except Exception as e:
            error_msg = str(e)
            if '401' in error_msg or '403' in error_msg:
                response_text = "❌ Authentication failed, please login again"
                st.session_state.authenticated = False
            else:
                response_text = f"❌ Error: {error_msg}"

    st.session_state.messages.append({
        "role": "agent",
        "content": response_text,
        "timestamp": datetime.now().strftime("%H:%M:%S")
    })


def display_message(msg):
    """Display single message"""
    timestamp = msg.get('timestamp', '')

    if msg['role'] == 'user':
        st.markdown(f"""
        <div class="user-message">
            <strong>👤 User</strong> <span style="color: #999;">{timestamp}</span>
            <p>{msg['content']}</p>
        </div>
        """, unsafe_allow_html=True)
    else:
        st.markdown(f"""
        <div class="agent-message">
            <strong>🤖 Agent</strong> <span style="color: #999;">{timestamp}</span>
            <p>{msg['content']}</p>
        </div>
        """, unsafe_allow_html=True)


def main():
    """Main function"""
    init_session_state()
    display_header()
    display_sidebar()

    col1, col2 = st.columns([3, 1])

    with col1:
        if not st.session_state.authenticated:
            st.markdown("## 💬 Chat")
            st.warning("👋 Please login to use the system")
        else:
            if st.session_state.current_scenario == "scenario_a":
                run_scenario_a()
                st.session_state.current_scenario = None
            elif st.session_state.current_scenario == "scenario_b":
                run_scenario_b()
                st.session_state.current_scenario = None
            elif st.session_state.current_scenario == "scenario_c":
                run_scenario_c()
                st.session_state.current_scenario = None

            st.markdown("## 💬 Chat")

            if not st.session_state.messages:
                st.info("👋 Welcome! Select a test scenario or type your message below.")
            else:
                for msg in st.session_state.messages:
                    display_message(msg)

            st.markdown("---")
            user_input = st.chat_input("Enter your question...")

            if user_input:
                st.session_state.messages.append({
                    "role": "user",
                    "content": user_input,
                    "timestamp": datetime.now().strftime("%H:%M:%S")
                })

                display_message(st.session_state.messages[-1])

                with st.chat_message("assistant"):
                    response = st.write_stream(stream_response(user_input))

                st.session_state.messages.append({
                    "role": "agent",
                    "content": response,
                    "timestamp": datetime.now().strftime("%H:%M:%S")
                })

                st.rerun()

    with col2:
        st.markdown("## 📊 Info")
        st.markdown("### 🛡️ Policy Rules")
        st.markdown("""
        **Rule 1:** High-Value Refund
        `amount > $1,000 → BLOCK`

        **Rule 2:** IROP Refund
        `status = CANCELLED → PERMIT`

        **Rule 3:** Loyalty Waiver
        `tier = gold/platinum → PERMIT`
        """)

        st.markdown("---")
        st.markdown("### 📦 Test Data")

        with st.expander("Users"):
            for user in st.session_state.db.users:
                st.text(f"{user['name']} ({user['loyalty_tier']})")

        with st.expander("Reservations"):
            for res in st.session_state.db.reservations:
                st.text(f"{res['pnr']}: ${res['amount_paid']}")


if __name__ == "__main__":
    main()
