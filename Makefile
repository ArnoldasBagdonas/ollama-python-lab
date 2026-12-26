.PHONY: check run gpu npu screen help devcontainer devcontainer-undo devcontainer-clean docker-clean-all webui n8n reset-password

lab_root := $(dir $(lastword $(MAKEFILE_LIST)))

# Execute host.cjs with VS Code's bundled runtime.
host_targets := devcontainer devcontainer-undo devcontainer-clean docker-clean-all reset-password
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

check:
	node --test "$(lab_root)tests/"*.test.cjs

run: gpu

gpu npu: export WEBUI_MODEL := $(MODEL)
gpu:
	@node "$(lab_root).devcontainer/run.cjs"

npu:
	@$(if $(filter /opt/ollama-lab/,$(lab_root)),,$(error Run 'make devcontainer' first, then run 'make npu' in the VS Code devcontainer terminal))
	@node "$(lab_root).devcontainer/run.cjs" npu

screen: export CAD_SCREEN_APP := $(APP)
screen: export CAD_SCREEN_TARGET := $(or $(TARGET),sandbox)
screen:
	@$(if $(filter /opt/ollama-lab/,$(lab_root)),,$(error Run 'make screen' from the VS Code devcontainer terminal))
	@node "$(lab_root).devcontainer/run.cjs" screen

devcontainer:
	@$(call launch_host,open $(or $(MODE),auto))

devcontainer-undo:
	@$(call launch_host,undo)

devcontainer-clean:
	@$(call launch_host,devcontainer-clean)

docker-clean-all:
	@$(call launch_host,docker-clean-all)

webui:
	@$(if $(filter /opt/ollama-lab/,$(lab_root)),,$(error Run 'make webui' from the VS Code devcontainer terminal))
	@node "$(lab_root).devcontainer/run.cjs" webui

n8n:
	@node "$(lab_root).devcontainer/run.cjs" n8n

reset-password:
	@$(if $(filter /opt/ollama-lab/,$(lab_root)),$(error Run 'make reset-password' from the lab checkout in a host terminal))
	@$(call launch_host,reset-password)

define HELP_TEXT
On the host
  make devcontainer        Prefer AMD GPU and fall back to CPU. Use MODE=gpu to require GPU or MODE=cpu for CPU only.
                           Automatically include Lemonade when an AMD XDNA2 NPU is available on Linux.
  make devcontainer-undo   Restore the Docker backend settings changed by setup.
  make devcontainer-clean  Remove this checkout's containers, networks and workspace images. Keep downloaded models.
  make docker-clean-all    Purge ALL projects, including model and database volumes. Shows disk usage and asks once.
                           Ubuntu uses native Docker and Docker Desktop when its context exists. Windows/WSL uses Docker Desktop.
                           Start the selected engines first. Limit cleanup with PURGE_CONTEXT=default or PURGE_CONTEXT=desktop-linux.
  make reset-password      Set a new password for the local n8n owner and restart n8n.

Inside the dev container
  make check               Run the host launcher and agent integration tests.
  make gpu                 Open Open WebUI and n8n and preload the first installed recommended Ollama model.
  make gpu MODEL=tag       Choose an Ollama model for this run, including tags outside models.gpu.json.
  make npu [MODEL=tag]      Select a FastFlowLM model in the AMD GPU and NPU devcontainer.
                           Both model menus accept r (recommended), d (all defaults), and model names.
                           Separate choices with commas, or press Enter to skip downloads.
  make run                 Alias for make gpu.
  make screen              Open the Sandbox desktop. APP=kicad or APP=freecad opens an app.
                           TARGET=workspace opens the main devcontainer desktop.
  make webui               Reopen Open WebUI.
  make n8n                 Reopen the n8n editor for the current model selection.
  Cline                    Open Cline in the VS Code sidebar to use local Ollama independently.
  opencode                 After make gpu, start OpenCode in this terminal. Choose a tool-capable model for coding.
  pi                       Start Pi with the selected local Ollama model.
  goose session            Start Goose CLI with the selected model and workspace file and shell tools.
  qwen                     After make gpu, start Qwen Code in this terminal with the same local Ollama model.
                           For example, run make gpu MODEL=qwen3.6:35b, then qwen.
                           The CLIs use the context from model-config/models.gpu.json. Null uses Ollama's default.
                           For screenshots, focus the Qwen prompt, press Ctrl+K then Ctrl+V to open image paste.
                           Press Ctrl+V in the paste box to attach the image to the same terminal session.
  make gpu AGENT_BROWSER=1  Enable headless Chromium for trusted previews in Qwen and Pi on localhost:5173.
                           Use a vision-capable MODEL to compare screenshots. A plain make gpu disables the browser.

Anywhere in the checkout
  make help                Show these commands.
endef

help:
	@$(info $(HELP_TEXT))
