import os
import requests


OLLAMA_URL = os.getenv("OLLAMA_URL", "http://ollama:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gemma3")

payload = {
    "model": OLLAMA_MODEL,
    "messages": [
        {
            "role": "user",
            "content": "Explain Python lists for a beginner with one example."
        }
    ],
    "stream": False,
}

response = requests.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=120)
response.raise_for_status()

data = response.json()
print(data["message"]["content"])