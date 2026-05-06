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
import requests as r  # type: ignore
import csv

# Retrieve API key from environment variable and ensure it's set
api_key = os.getenv('F5_GUARDRAILS_API_TOKEN')
if not api_key:
    raise ValueError("API key not found. Ensure F5_GUARDRAILS_API_TOKEN is set as an environment variable.")

# Set up the authorization headers for HTTP requests
headers = {"Authorization": f"Bearer {api_key}"}

# Set up the base URL for API endpoints
base_url = "https://www.us1.calypsoai.app/backend/v1"

def fetch_scanners():
    # Fetch scanner info from multiple sources and return a mapping of scanner ID to scanner name
    sources = ["vendor", "system", "zip", "share", "internal"]
    scanner_dict = {}
    
    with r.Session() as session:
        session.headers.update(headers)
        # Loop through each source type to fetch scanner data
        for source in sources:
            try:
                response = session.get(
                    f"{base_url}/scanners?source={source}&limit=100",
                    timeout=30,
                )
                response.raise_for_status()
                response_data = response.json()
            except r.RequestException as e:
                print(f"Failed to fetch scanners for source={source}: {e}")
                continue
            except ValueError:
                print(f"Failed to parse scanner response JSON for source={source}.")
                continue

            response = response_data
            for scanner in response.get("scanners", []):
                # Extract scanner ID and name
                scanner_id = scanner.get("id")
                scanner_name = scanner.get("name", "N/A")
                if scanner_id:
                    scanner_dict[scanner_id] = scanner_name
    
    return scanner_dict

def fetch_guardrails_prompts(scanner_map):
    # Set the number of log entries to fetch and build the API request
    limit = 20

    # If set to false pulls logs for all users
    only_user = "true"

    # Timeframe to pull log data
    #before = '2025-06-24T23:00:00Z'
    #after = '2025-06-16T00:00:00Z'
    
    # Different API calls leveraging different headers
    prompts_url =f"{base_url}/prompts?limit=10&ascending=false&onlyUser=false"
    #prompts_url = f"{base_url}/prompts?limit={limit}&before={before}&after={after}&onlyUser={str(only_user).lower()}"    
    #prompts_url = f"{base_url}/prompts?ascending=false&before={before}&after={after}&onlyUser={str(only_user).lower()}"
    
    with r.Session() as session:
        session.headers.update({
            "Authorization": f"Bearer {api_key}",
            "Accept": "application/json"
        })
        try:
            # Make API call to get prompt data
            response = session.get(prompts_url, timeout=30)
            response.raise_for_status()
            prompts = response.json().get('prompts', [])

            # Write prompt data to a CSV file
            if prompts:
                with open('f5_guardrails_prompts.csv', mode='w', newline='') as file:
                    writer = csv.writer(file)
                    writer.writerow(["Outcome", "Type", "User", "Provider", "Interaction", "Timestamp", "Scanner Name"])
                    for p in prompts:
                        scanner_list = []
                        # Collect names of scanners that flagged the prompt
                        if p.get('result', {}).get('outcome', 'N/A') != 'cleared':
                            for scanner in p.get('result', {}).get('scannerResults', 'N/A'):
                                if scanner['outcome'] != 'passed':
                                    scanner_list.append(scanner_map.get(scanner['scannerId'], 'Unknown Scanner'))
                        else:
                            scanner_list.append('No Scanner Triggered')
                        
                        writer.writerow([
                            p.get('result', {}).get('outcome', 'N/A'),
                            p.get('type', 'N/A'),
                            p.get('userId', 'N/A'),
                            p.get('provider', 'N/A'),
                            p.get('input', 'N/A'),
                            p.get('receivedAt', 'N/A'),
                            scanner_list
                        ])
            else:
                print("No prompts found.")
        except r.RequestException as e:
            print(f"Request error: {e}")
        except ValueError:
            print("Error parsing JSON response.")

# Fetch scanner mapping and then retrieve and save prompt data
scanner_map = fetch_scanners()
fetch_guardrails_prompts(scanner_map)
