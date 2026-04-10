import requests

OLLAMA_URL = "http://ollama:11434/api/chat"
MODEL = "gemma3"

payload = {
    "model": MODEL,
    "messages": [
        {
            "role": "user",
            "content": "Explain Python lists for a beginner with one example."
        }
    ],
    "stream": False,
}

response = requests.post(OLLAMA_URL, json=payload, timeout=120)
response.raise_for_status()

data = response.json()
print(data["message"]["content"])