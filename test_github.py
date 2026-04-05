import requests
import os
from dotenv import load_dotenv

load_dotenv()

token = os.getenv('GITHUB_TOKEN')
headers = {
    'Authorization': f'token {token}',
    'Accept': 'application/vnd.github.v3+json'
}

username = 'octocat' # Test with a known user or leave empty to test token auth
url = f'https://api.github.com/user' # Get current user to test token

resp = requests.get(url, headers=headers)
print(f"Status Code: {resp.status_code}")
if resp.status_code == 200:
    print(f"Success! Authenticated as: {resp.json().get('login')}")
else:
    print(f"Error: {resp.json()}")
