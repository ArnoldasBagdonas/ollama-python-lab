.PHONY: benchmark check run help devcontainer devcontainer-undo devcontainer-clean docker-clean-all

lab_root := $(dir $(lastword $(MAKEFILE_LIST)))

# Execute host.cjs with VS Code's bundled runtime.
host_targets := devcontainer devcontainer-undo devcontainer-clean docker-clean-all
$(host_targets): export ELECTRON_RUN_AS_NODE := 1

ifneq ($(strip $(WSL_DISTRO_NAME) $(filter Windows_NT,$(OS))),)
$(host_targets): SHELL := powershell.exe
$(host_targets): .SHELLFLAGS := -NoProfile -Command
$(host_targets): export LAB_HOST_SCRIPT := $(CURDIR)/.devcontainer/host.cjs
ifdef WSL_DISTRO_NAME
# WSL translates the checkout path for Windows, including Linux filesystem checkouts.
$(host_targets): export WSLENV := LAB_HOST_SCRIPT/pw:ELECTRON_RUN_AS_NODE/w:PURGE_CONTEXT/w$(if $(WSLENV),:$(WSLENV))
endif
define launch_host
$$code = Get-Command code.cmd -ErrorAction SilentlyContinue; \
if ($$code) { $$runtime = Join-Path (Split-Path (Split-Path $$code.Source)) 'Code.exe' }; \
if (!$$runtime -or !(Test-Path -LiteralPath $$runtime)) { $$runtime = (Get-Command node.exe -ErrorAction SilentlyContinue).Source }; \
if (!$$runtime) { throw 'Install desktop VS Code and put code.cmd on PATH.' }; \
$$script = '"' + $$env:LAB_HOST_SCRIPT + '"'; \
$$process = Start-Process -FilePath $$runtime -ArgumentList $$script, '$(1)' -NoNewWindow -Wait -PassThru; \
exit $$process.ExitCode
endef
else
define launch_host
code_cli=$$(command -v code) && code_cli=$$(readlink -f "$$code_cli"); \
case "$$code_cli" in \
  */snap) runtime=/snap/code/current/usr/share/code/code ;; \
  ?*) runtime="$$(dirname "$$code_cli")/../code" ;; \
  *) runtime='' ;; \
esac; \
if [ ! -x "$$runtime" ]; then runtime=$$(command -v node) || { echo 'Install desktop VS Code and put code on PATH.' >&2; exit 1; }; fi; \
exec "$$runtime" .devcontainer/host.cjs $(1)
endef
endif

benchmark:
	python "$(lab_root)app/benchmark.py" --mode $(or $(MODE),cpu) $(ARGS)

check:
	cd "$(lab_root)" && python -m unittest discover -s tests
	node --test "$(lab_root)tests/"*.test.cjs

run: export WEBUI_MODEL := $(MODEL)
run:
	@node "$(lab_root).devcontainer/run.cjs"

devcontainer:
	@$(call launch_host,open $(or $(MODE),auto))

devcontainer-undo:
	@$(call launch_host,undo)

devcontainer-clean:
	@$(call launch_host,devcontainer-clean)

docker-clean-all:
	@$(call launch_host,docker-clean-all)

define HELP_TEXT
On the host
  make devcontainer        Prefer AMD GPU and fall back to CPU. Use MODE=gpu to require GPU or MODE=cpu for CPU only.
  make devcontainer-undo   Restore the Docker backend settings changed by setup.
  make devcontainer-clean  Remove this checkout's containers, networks and workspace images. Keep downloaded models.
  make docker-clean-all    Purge ALL projects, including model and database volumes. Shows disk usage and asks once.
                           Ubuntu uses native Docker and Docker Desktop when its context exists. Windows/WSL uses Docker Desktop.
                           Start the selected engines first. Limit cleanup with PURGE_CONTEXT=default or PURGE_CONTEXT=desktop-linux.

Inside the dev container
  make benchmark           Run the full suite. MODE=cpu (default), MODE=gpu or MODE=both.
  make check               Run the Python and Node.js tests.

  Example: make benchmark MODE=both ARGS="--model gemma3:270m-it-qat --case reasoning_discount"

Experimental features inside the dev container
  make run                 Start Open WebUI and preload the first installed recommended model.
                           Combine r (recommended), d (all defaults), and model names with commas.
                           Press Enter on an empty line to skip downloads.
  make run MODEL=tag       Choose an Ollama model for this run, including tags outside models.json.
  Cline                    Open Cline in the VS Code sidebar to use local Ollama independently.
  opencode                 After make run, start OpenCode in this terminal. Choose a tool-capable model for coding.
  pi                       Start Pi with the selected local Ollama model.
  qwen                     After make run, start Qwen Code in this terminal with the same local Ollama model.
                           For example, run make run MODEL=qwen3.6:35b, then qwen.
                           The CLIs use the context from models.json. Null uses Ollama's default.
                           For screenshots, focus the Qwen prompt, press Ctrl+K then Ctrl+V to open image paste.
                           Press Ctrl+V in the paste box to attach the image to the same terminal session.
  make run AGENT_BROWSER=1  Enable headless Chromium for trusted previews in Qwen and Pi on localhost:5173.
                           Use a vision-capable MODEL to compare screenshots. A plain make run disables the browser.

Anywhere in the checkout
  make help                Show these commands.

For all benchmark flags, run make benchmark ARGS=--help inside the container.
endef

help:
	@$(info $(HELP_TEXT))
