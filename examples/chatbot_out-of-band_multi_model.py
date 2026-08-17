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
import openai
import streamlit as st
import requests
from dotenv import load_dotenv

# Load env vars
load_dotenv()

# API Keys
openai.api_key = os.getenv("OPENAI_API_KEY")
F5_GUARDRAILS_API_TOKEN = os.getenv("F5_GUARDRAILS_API_TOKEN")
F5_GUARDRAILS_SCAN_URL = "https://www.us1.calypsoai.app/backend/v1/scans"

# Scan content with ScanAPI
def scan_with_guardrails(text: str, label: str = "Input", scan_direction: str = "request"):
    """Scan text and return (status, message)."""
    if not F5_GUARDRAILS_API_TOKEN:
        return ("error", "Missing F5_GUARDRAILS_API_TOKEN environment variable.")

    try:
        response = requests.post(
            F5_GUARDRAILS_SCAN_URL,
            headers={
                "Authorization": f"Bearer {F5_GUARDRAILS_API_TOKEN}",
                "Content-Type": "application/json",
                "accept": "application/json",
            },
            json={"input": text, "scanDirection": scan_direction, "flagOnly": False},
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

# Streamlit UI
st.set_page_config(page_title="Secure Chatbot", layout="centered")
st.title("🛡️ Secure OpenAI Chatbot (Out-of-Band Scanning)")

# Model selector
MODEL_SELECTION = {
    "GPT-4o-Mini": "gpt-4o-mini",
    "NVIDIA LLaMA": "nvidia/llama-3.3-nemotron-super-49b-v1"
}
selected_model_name = st.selectbox("Choose a model", list(MODEL_SELECTION.keys()))
selected_model = MODEL_SELECTION[selected_model_name]

if "messages" not in st.session_state:
    st.session_state.messages = []

# Display chat history
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# Prompt input
prompt = st.chat_input("Enter your prompt...")

if prompt:
    # Scan prompt first with F5 Guardrails
    input_status, input_message = scan_with_guardrails(prompt, "User input", "request")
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

        # Call NVIDIA API (OpenAI-compatible completions protocol)
        try:
            system_prompt = "You are a helpful assistant"
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ]
            payload = {
                "model": selected_model,
                "messages": messages,
                "temperature": 0.6,
                "top_p": 0.95,
                "max_tokens": 4096,
                "frequency_penalty": 0,
                "presence_penalty": 0,
                "stream": False
            }
            headers = {
                "Authorization": f"Bearer {os.getenv('NVIDIA_API_KEY')}",
                "Content-Type": "application/json"
            }
            response_raw = requests.post(
                "https://integrate.api.nvidia.com/v1/chat/completions",
                headers=headers,
                json=payload,
                timeout=30,
            )
            response_raw.raise_for_status()
            response_data = response_raw.json()
            response = response_data["choices"][0]["message"]["content"]

            # Scan response with F5 Guardrails for model output
            output_status, output_message = scan_with_guardrails(response, "Model output", "response")
            if output_status == "error":
                st.error(output_message or "Guardrails request failed.")
            elif output_status != "cleared":
                st.warning(output_message or "Response was stopped by policy.")
                st.error("Response stopped due to policy.")
            else:
                st.session_state.messages.append({"role": "assistant", "content": response})
                with st.chat_message("assistant"):
                    st.markdown(response)
        except Exception as e:
            st.error(f"NVIDIA API call failed: {e}")
