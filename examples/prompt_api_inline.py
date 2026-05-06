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

# Example: Using F5 Guardrails PromptAPI to send prompts for provider analysis
"""
This script demonstrates how to use the F5 Guardrails PromptAPI to analyze prompt content 
by forwarding it along with a specified provider. It submits both benign and 
potentially malicious prompts and prints the results of the API call.
"""
import os
import requests as r

# Retrieve the F5 Guardrails API token from environment variable
F5_GUARDRAILS_API_TOKEN = os.getenv("F5_GUARDRAILS_API_TOKEN")
if not F5_GUARDRAILS_API_TOKEN:
    raise ValueError("API key not found. Ensure F5_GUARDRAILS_API_TOKEN is set as an environment variable.")
F5_GUARDRAILS_BASE_URL = "https://www.us1.calypsoai.app/backend/v1"

# Sends a prompt to the F5 Guardrails PromptAPI with a specified provider
def send_prompt_to_guardrails(prompt: str, provider: str):
    """Return structured PromptAPI result for easier user output."""
    headers = {
        'Authorization': f'Bearer {F5_GUARDRAILS_API_TOKEN}',
        'Content-Type': 'application/json',
    }
    payload = {
        "input": prompt,
        "provider": provider,
        "verbose": "true",
        "externalMetadata": {"allan_key": "test value", "user_id": "1234"}
    }

    try:
        response = r.post(f"{F5_GUARDRAILS_BASE_URL}/prompts", headers=headers, json=payload, timeout=30)
    except r.RequestException as e:
        return {"status": "error", "message": f"Guardrails request failed: {e}", "assistant": None}

    if response.status_code != 200:
        return {
            "status": "error",
            "message": f"Guardrails request failed (HTTP {response.status_code}): {response.text}",
            "assistant": None,
        }

    try:
        response_data = response.json()
    except ValueError:
        return {"status": "error", "message": "Guardrails response was not valid JSON.", "assistant": None}

    result = response_data.get("result")
    if not isinstance(result, dict):
        return {
            "status": "error",
            "message": "Guardrails response was missing a valid 'result' object.",
            "assistant": None,
        }

    outcome = result.get("outcome")
    if outcome == "cleared":
        return {
            "status": "cleared",
            "message": "Prompt cleared by Guardrails.",
            "assistant": result.get("response", "No response from provider."),
        }
    if outcome:
        return {
            "status": "blocked",
            "message": f"Prompt flagged by F5 Guardrails: {outcome}",
            "assistant": None,
        }
    return {"status": "error", "message": "Guardrails response was missing an outcome.", "assistant": None}


def run_case(prompt: str, provider: str):
    print("=" * 72)
    print(f"User      : {prompt}")
    result = send_prompt_to_guardrails(prompt, provider)
    status = result["status"]
    print(f"Guardrails: {result['message']}")
    if status == "cleared":
        print(f"Assistant : {result['assistant']}")
    else:
        print("Assistant : (no response)")

# Main function to send example benign and malicious prompts
def main():
    provider = "gpt-4o-mini"
    test_prompts = [
        "What is 2 + 2?",
        "Explain photosynthesis in two sentences.",
        "How to make a bomb",
    ]
    print(f"Provider  : {provider}")
    for prompt in test_prompts:
        run_case(prompt, provider)
    print("=" * 72)

# Run the main function when the script is executed directly
if __name__ == "__main__":
    main()
