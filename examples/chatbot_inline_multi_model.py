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
import streamlit as st
import requests
from dotenv import load_dotenv

# Load environment variables
load_dotenv()
F5_GUARDRAILS_API_TOKEN = os.getenv("F5_GUARDRAILS_API_TOKEN")  # PromptAPI uses F5_GUARDRAILS_API_TOKEN
F5_GUARDRAILS_PROMPT_API_URL = "https://www.us1.calypsoai.app/backend/v1/prompts"

# Select the provider that F5 Guardrails will route to
# F5_GUARDRAILS_PROVIDER = "CAI-gpt-40-Mini"

def analyze_with_promptapi(prompt: str, provider: str, label: str = "Prompt"):
    """Send prompt to PromptAPI and return (status, response, error_message)."""
    if not F5_GUARDRAILS_API_TOKEN:
        return ("error", None, "Missing F5_GUARDRAILS_API_TOKEN environment variable.")

    headers = {
        "Authorization": f"Bearer {F5_GUARDRAILS_API_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {"input": prompt, "provider": provider}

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

# Streamlit setup
st.set_page_config(page_title="Secure Chatbot (PromptAPI)", layout="centered")
st.title("🛡️ Secure OpenAI Chatbot (PromptAPI Scanning)")

if "messages" not in st.session_state:
    st.session_state.messages = []

# Display message history
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# Select model provider
model_options = {
    "GPT-4o-Mini": "CAI-gpt-40-Mini",
    "BioNeMo": "Nemotron"
}
selected_model_name = st.selectbox("Choose a model", list(model_options.keys()))
selected_provider = model_options[selected_model_name]

# Input from user
prompt = st.chat_input("Enter your prompt...")

if prompt:
    status, response, error_message = analyze_with_promptapi(prompt, selected_provider, "User input")
    if status == "error":
        st.error(error_message or "Guardrails request failed.")
    elif status == "blocked":
        st.warning(error_message or "Prompt was blocked by policy.")
        st.error("Prompt blocked due to policy.")
    else:
        st.session_state.messages.append({"role": "user", "content": prompt})
        st.session_state.messages.append({"role": "assistant", "content": response})

        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            st.markdown(response)
