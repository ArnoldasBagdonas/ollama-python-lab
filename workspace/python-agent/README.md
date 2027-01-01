# Run the local Python agent

This example asks two specialist agents for opposing arguments. The moderator calls both specialists as tools, then hands off to a Markdown editor. Each specialist returns arguments in a Pydantic schema. All four agents use the same local Ollama model with SDK tracing disabled.

## Launch in the devcontainer

The example uses the first recommendation in the [lab model catalog](../../model-config/models.ollama.json), currently `qwen3.6:35b`. Install it once, then launch the example.

```sh
make ollama ACTION=install MODEL=qwen3.6:35b
make ollama
cd /workspace/python-agent
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python agent.py
```

The default question asks whether a small team should try a four-day workweek. Pass a different question as an argument. Use `--model` to select another installed model with tool support or `--base-url` to use a different Ollama OpenAI-compatible endpoint.

```sh
.venv/bin/python agent.py "Should a small team switch to a four-day workweek?"
```

The orchestration pattern comes from Sabaybiometzger’s tutorial. [Build a Local Agent System with Ollama](https://medium.com/@sabaybiometzger/build-a-local-agent-system-with-the-openai-agents-sdk-and-ollama-3901e2550ed9)
