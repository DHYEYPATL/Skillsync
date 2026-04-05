from groq import Groq
import os
from dotenv import load_dotenv

load_dotenv()

key = os.getenv('GROQ_API_KEY')
client = Groq(api_key=key)

try:
    response = client.chat.completions.create(
        model='llama-3.3-70b-versatile',
        messages=[{'role': 'user', 'content': 'Hello, are you working?'}],
        max_tokens=10,
    )
    print(f"Groq Result: {response.choices[0].message.content}")
except Exception as e:
    print(f"Groq Error: {str(e)}")
