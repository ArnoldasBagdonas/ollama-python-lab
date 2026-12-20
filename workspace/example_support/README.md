# Shared Python setup for examples 01–07

Each numbered folder contains a script you can run. This folder holds the Python dependencies and Ollama connection code those scripts share.

| File | How the examples use it |
| --- | --- |
| [pyproject.toml](pyproject.toml) | Lists the Python dependencies that pip installs along with the shared `lab_ollama` module. |
| [lab_ollama.py](lab_ollama.py) | Reads the Ollama address and model from `~/.pi/agent/models.json`, the profile that `make run` publishes inside the devcontainer. |

Examples 01 and 02 call `selected_profile()` and create their own client so you can see how each API works. Examples 03–07 call `local_agent_model()`, which opens an Agents SDK connection to the same Ollama service and disables SDK tracing.

Install the helper once in your Python environment.

```sh
python -m pip install -e /workspace/example_support
```

Once `make run` has selected the LLM, you can start the joke-telling agent from its folder.

```sh
cd /workspace/03_first_agent
python main.py
```
