# Copyright F5, Inc. 2026
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#     http://www.apache.org/licenses/LICENSE-2.0
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import os
from typing import Optional

import streamlit as st
import requests
from dotenv import load_dotenv

# Load env vars
load_dotenv()

# API Keys
CALYPSOAI_TOKEN = os.getenv("CALYPSOAI_TOKEN") or os.getenv("F5_API_TOKEN")
#PROJECT_A_API_TOKEN = os.getenv("PROJECT_A_API_TOKEN")
#PROJECT_B_API_TOKEN = os.getenv("PROJECT_B_API_TOKEN")
SCAN_PROJECT_ID = ''
PROMPT_PROJECT_ID = ''
F5_GUARDRAILS_SCAN_URL = "https://www.us1.calypsoai.app/backend/v1/scans"
F5_GUARDRAILS_PROMPT_API_URL = "https://www.us1.calypsoai.app/backend/v1/prompts"

# Select the provider that F5 Guardrails will route to
F5_GUARDRAILS_PROVIDER = "gpt-4o-mini"


# Scan content with ScanAPI
def scan_with_guardrails(
    text: str,
    project_id: Optional[str] = None,
    label: str = "Input",
    scan_direction: str = "request",
):
    """Scan text and return (status, message)."""
    api_token = CALYPSOAI_TOKEN or PROJECT_A_API_TOKEN
    if not api_token:
        return ("error", "Missing CALYPSOAI_TOKEN, F5_API_TOKEN, or PROJECT_A_API_TOKEN environment variable.")

    payload = {"input": text, "scanDirection": scan_direction, "flagOnly": False}
    if project_id:
        payload["project"] = project_id

    try:
        response = requests.post(
            F5_GUARDRAILS_SCAN_URL,
            headers={
                "Authorization": f"Bearer {api_token}",
                "Content-Type": "application/json",
                "accept": "application/json",
            },
            json=payload,
            timeout=30,
        )
    except requests.RequestException as e:
        return ("error", f"{label} Guardrails scan request failed: {e}")

    if response.status_code != 200:
        return (
            "error",
            f"{label} Guardrails scan failed (HTTP {response.status_code}): {response.text}",
        )

    try:
        response_data = response.json()
    except ValueError:
        return ("error", f"{label} Guardrails scan response was not valid JSON.")

    result = response_data.get("result")
    if not isinstance(result, dict):
        return ("error", f"{label} Guardrails scan response was missing a valid 'result' object.")

    outcome = result.get("outcome")
    if outcome == "cleared":
        return ("cleared", None)
    if outcome == "redacted":
        return ("redacted", f"{label} was redacted by F5 Guardrails.")
    if outcome == "flagged":
        return ("flagged", f"{label} was flagged by F5 Guardrails.")
    if outcome == "blocked":
        return ("blocked", f"{label} was blocked by F5 Guardrails.")
    if outcome:
        return ("blocked", f"{label} returned unexpected Guardrails outcome: {outcome}")
    return ("error", f"{label} Guardrails scan response was missing an outcome.")

def cai_promptapi(prompt: str, provider: str, project_id: Optional[str] = None, label: str = "Prompt"):
    """Send prompt to PromptAPI and return (status, response, error_message)."""
    api_token = CALYPSOAI_TOKEN or PROJECT_B_API_TOKEN
    if not api_token:
        return ("error", None, "Missing CALYPSOAI_TOKEN, F5_API_TOKEN, or PROJECT_B_API_TOKEN environment variable.")

    headers = {
        "Authorization": f"Bearer {api_token}",
        "Content-Type": "application/json",
    }
    payload = {"input": prompt, 
               "provider": provider,
               "externalMetadata": {"userid": "1234567", "user_email": "john_smith@gmail.com"}
               }
    if project_id:
        payload["project"] = project_id

    try:
        response = requests.post(
            F5_GUARDRAILS_PROMPT_API_URL,
            headers=headers,
            json=payload,
            timeout=30,
        )
    except requests.RequestException as e:
        return ("error", None, f"{label} Guardrails request failed: {e}")

    if response.status_code != 200:
        error_detail = response.text
        try:
            error_json = response.json()
            if isinstance(error_json, dict):
                error_detail = error_json.get("message") or error_json.get("error") or response.text
        except ValueError:
            pass
        return (
            "error",
            None,
            f"{label} Guardrails request failed (HTTP {response.status_code}): {error_detail}",
        )

    try:
        response_data = response.json()
    except ValueError:
        return ("error", None, f"{label} Guardrails response was not valid JSON.")

    result = response_data.get("result")
    if not isinstance(result, dict):
        return ("error", None, f"{label} Guardrails response was missing a valid 'result' object.")

    outcome = result.get("outcome")
    if outcome == "cleared":
        return ("cleared", result.get("response", "No response from provider."), None)
    if outcome:
        return ("blocked", None, f"{label} was flagged by F5 Guardrails PromptAPI: {outcome}")
    return ("error", None, f"{label} Guardrails response was missing an outcome.")

# Streamlit UI
st.set_page_config(page_title="Secure Chatbot", layout="centered")
st.title("🛡️ Secure Chatbot (ScanAPI + PromptAPI)")

if "messages" not in st.session_state:
    st.session_state.messages = []

# Display chat history
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# Prompt input
prompt = st.chat_input("Enter your prompt...")

if prompt:
    # Scan prompt first
    input_status, input_message = scan_with_guardrails(
        prompt,
        SCAN_PROJECT_ID,
        "User input",
        "request",
    )
    if input_status == "error":
        st.error(input_message or "Guardrails request failed.")
    elif input_status != "cleared":
        st.warning(input_message or "Prompt was stopped by policy.")
        st.error("Prompt stopped due to policy.")
    else:
        # Add to history
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        # Send cleared prompts through PromptAPI so F5 Guardrails routes the request
        # to the configured provider connection.
        status, llm_response, error_message = cai_promptapi(
            prompt,
            F5_GUARDRAILS_PROVIDER,
            PROMPT_PROJECT_ID,
            "User input",
        )
        if status == "error":
            st.error(error_message or "PromptAPI request failed.")
        elif status != "cleared":
            st.warning(error_message or "Prompt was stopped by PromptAPI policy.")
            st.error("Prompt stopped due to policy.")
        else:
            st.session_state.messages.append({"role": "assistant", "content": llm_response})
            with st.chat_message("assistant"):
                st.markdown(llm_response)
