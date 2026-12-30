# Run the local Python agent

This example asks two specialist agents for opposing arguments. The moderator calls both specialists as tools, then hands off to a Markdown editor. Each specialist returns arguments in a Pydantic schema. All four agents use the same local Ollama model with SDK tracing disabled.

## Launch in the devcontainer

```sh
make gpu MODEL=qwen3:4b
cd /workspace/python-agent
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python agent.py
```

The default question asks whether a small team should try a four-day workweek. To change the question or use another installed model that supports tool calling, pass the question and its Ollama tag. Use `--base-url` if your Ollama OpenAI-compatible endpoint is elsewhere.

```sh
.venv/bin/python agent.py --model qwen3.6:35b "Should a small team switch to a four-day workweek?"
```

The orchestration pattern comes from Sabaybiometzger’s tutorial. [Build a Local Agent System with Ollama](https://medium.com/@sabaybiometzger/build-a-local-agent-system-with-the-openai-agents-sdk-and-ollama-3901e2550ed9)
