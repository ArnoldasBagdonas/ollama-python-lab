# Ollama Python Lab

Welcome! This project helps you learn how to use a local AI model (LLM) with Python, using Visual Studio Code and Dev Containers. No need to install Ollama on your computer—everything runs in containers for easy setup on both Windows and Linux.

---

## What You’ll Learn

This project is for beginners who want to:

- Understand what Ollama is
- Run an AI model locally
- Send prompts to a model from Python
- See how containerized development works
- Build a foundation for more advanced AI tools later

This is a simple, learning-focused setup—not a production AI platform.

---

## How It Works

The project uses two containers:

### 1. `workspace` (your Python environment)
- Where you write and run Python code
- Install packages and experiment with scripts
- Send API requests to the model

### 2. `ollama` (the model server)
- Runs the Ollama server
- Serves the model API on port `11434`
- Stores downloaded models in a persistent Docker volume (`ollama-data`)
- Accessible from Python at `http://ollama:11434`

**Why two containers?**

Keeping Python and Ollama separate makes things easier to debug, more portable, and avoids mixing development tools with model serving.

**Persistent storage:**

Models are large files. They’re stored in a Docker volume so you don’t have to re-download them every time you rebuild the containers.

---

## Project Structure

```text
.
├── .devcontainer/
│   ├── devcontainer.json
│   ├── docker-compose.yml
│   └── Dockerfile
├── app/
│   ├── main.py
│   └── requirements.txt
└── README.md
```

---

## Getting Started

### Requirements

- Visual Studio Code
- Dev Containers extension
- Docker (Docker Engine for Linux, Docker Desktop for Windows)

**Recommended:**
- At least 16 GB RAM
- Enough free disk space for models

### First-Time Setup

1. **Open the project in VS Code**
2. **Reopen in Container**
	- Use the Command Palette: `Dev Containers: Reopen in Container`
	- VS Code will build the workspace and start the Ollama service
3. **Check if Ollama is running**
	- Open a terminal in the workspace container and run:
	  ```sh
	  curl http://ollama:11434/api/tags
	  ```
	- You should see a JSON response (it may be empty at first)

### Download Your First Model

Before you can chat with a model, download one:

```sh
curl http://ollama:11434/api/pull -d '{
  "name": "gemma3"
}'
```

This may take a while, depending on your internet speed and the model size.

After it finishes, check again:

```sh
curl http://ollama:11434/api/tags
```

You can repeat this for any model you want to test. Examples:

```sh
curl http://ollama:11434/api/pull -d '{
  "name": "llama3.2:1b"
}'

curl http://ollama:11434/api/pull -d '{
  "name": "llama3.2:3b"
}'

curl http://ollama:11434/api/pull -d '{
  "name": "qwen2.5-coder:3b"
}'

curl http://ollama:11434/api/pull -d '{
  "name": "qwen3:4b"
}'

curl http://ollama:11434/api/pull -d '{
  "name": "gemma3:4b"
}'
```

Absolute minimum resource usage:
```sh
curl http://ollama:11434/api/pull -d '{
  "name": "gemma3:270m-it-qat"
}'
```

Fastest tiny model for normal chat/testing:
```sh
curl http://ollama:11434/api/pull -d '{
  "name": "qwen2.5:0.5b-instruct"
}'
```



#### Model Comparison Table

| Model              | Speed   | Instruction Following | Output Quality        | Notes                                           |
|--------------------|---------|-----------------------|-----------------------|-------------------------------------------------|
| llama3.2:1b        | Fast    | Basic                 | Basic                 | Good for quick tests on low-resource machines   |
| llama3.2:3b        | Medium  | Good                  | Good                  | Solid default beginner model                    |
| qwen2.5-coder:3b   | Medium  | Good                  | Strong for code tasks | Useful when testing Python or debugging prompts |
| qwen3:4b           | Medium  | Good                  | Strong                | Good general comparison model                   |
| gemma3:4b          | Medium  | Good                  | Good                  | Useful for broader experiments                  |

### Run the Example Python Script

Once a model is available, run:

```sh
python app/main.py
```

This script sends a prompt to the Ollama API and prints the response.

### Run the same test with different models
Once main.py reads OLLAMA_MODEL, run the same script with different model names.

Good for quick tests on low-resource machines:
```sh
OLLAMA_MODEL=llama3.2:1b python app/main.py
```

Solid default beginner model:
```sh
OLLAMA_MODEL=llama3.2:3b python app/main.py
```

Useful when testing Python or debugging prompts:
```sh
OLLAMA_MODEL=qwen2.5-coder:3b python app/main.py
```

Good general comparison model:
```sh
OLLAMA_MODEL=qwen3:4b python app/main.py
```

Useful for broader experiments:
```sh
OLLAMA_MODEL=gemma3:4b python app/main.py
```


---

## Typical Workflow

1. Pull a model
2. Edit `app/main.py`
3. Run the script
4. Check the output
5. Change the prompt
6. Repeat

This loop helps you learn the basics before moving on to more complex tasks.

---

## API Endpoint

Inside the workspace container, your Python code sends chat messages to:

```
http://ollama:11434/api/chat
```

---

## Why CPU-First?

This setup is designed to work everywhere, so it doesn’t assume you have a GPU. It runs on CPU by default, which is slower but more reliable for beginners. GPU acceleration is possible, but depends on your hardware and Docker setup.

---

## Common Issues

**1. `curl http://ollama:11434/api/tags` fails**

- Ollama service isn’t running
- Dev Container didn’t start correctly
- Docker isn’t running

Check with:

```sh
docker compose ps
```

**2. Model responses are slow**

- The model is too large for your machine
- Not enough RAM
- Running on CPU only

Try a smaller model first.

**3. Models re-download after rebuild**

- The `ollama-data` volume might not be mounted correctly. Check your Docker Compose file.

---

## Learning Path

Use this project in stages:

1. **Basic prompts:**
	- Send one prompt, get one response
	- Understand the request/response format
2. **Reusable Python client:**
	- Wrap the API call in a function
	- Make prompt handling easier
3. **Interactive chat:**
	- Create a loop to read user input
	- Send multiple messages to keep context
4. **Simple tools:**
	- Add Python functions (list files, read a file, summarize a file)
5. **Beginner-safe agent patterns:**
	- Let the model choose from a small, safe tool list
	- Avoid giving full shell access at first

Jumping straight to a fully autonomous agent is confusing—start simple and build up.

---

## Security Tips

Even for local learning, keep these in mind:

**Good practice:**
- Keep the toolset small
- Avoid unrestricted shell execution
- Don’t mount sensitive host directories
- Treat generated code as untrusted until you review it

**Bad practice:**
- Giving the model full shell access immediately
- Exposing Ollama to the whole network
- Storing secrets in example code

---

## Customization Ideas

Once you’re comfortable, try adding:

- An interactive chat script
- Automatic model download on first run
- Healthchecks in `docker-compose.yml`
- A simple CLI wrapper
- A notebook for experiments
- Structured output handling in Python
- File tools for beginner agent experiments

---

## Next Steps

Here are some ways to expand:

1. **Interactive chat:**
	- Turn the script into a terminal chat loop
2. **Model selector:**
	- Choose a model with an environment variable
3. **Simple agent:**
	- Add a few Python tools and let the model pick

---

## What This Project Is Not

This project does **not** aim to provide:

- Production deployment
- Advanced orchestration
- GPU portability guarantees
- A hardened security sandbox
- A full autonomous coding agent

These can come later—first, focus on learning the basics.

---

## Summary

This project gives you a clean, beginner-friendly way to learn local AI development with Python:

- Self-contained
- Containerized
- Cross-platform
- Simple to understand
- Easy to expand later

If you can run the setup and understand how Python talks to the model, you’re on the right track!
