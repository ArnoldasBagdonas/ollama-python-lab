cleanup_targets := devcontainer-clean model-storage-clean docker-clean-all
.PHONY: check ollama screen help devcontainer $(cleanup_targets) webui n8n recover-account

lab_root := $(dir $(lastword $(MAKEFILE_LIST)))

# Execute host/devcontainer-cli.cjs with VS Code's bundled runtime.
host_targets := devcontainer $(cleanup_targets) recover-account
$(host_targets): export ELECTRON_RUN_AS_NODE := 1

ifneq ($(strip $(WSL_DISTRO_NAME) $(filter Windows_NT,$(OS))),)
$(host_targets): SHELL := powershell.exe
$(host_targets): .SHELLFLAGS := -NoProfile -Command
$(host_targets): export LAB_HOST_SCRIPT := $(CURDIR)/.devcontainer/host/devcontainer-cli.cjs
ifdef WSL_DISTRO_NAME
# WSL translates the checkout path for Windows, including Linux filesystem checkouts.
$(host_targets): export WSLENV := LAB_HOST_SCRIPT/pw:ELECTRON_RUN_AS_NODE/w:PURGE_CONTEXT/w:LAB_RECOVERY_APP/w$(if $(WSLENV),:$(WSLENV))
endif
define launch_host
$$code = Get-Command code.cmd -ErrorAction SilentlyContinue; \
if ($$code) { $$runtime = Join-Path (Split-Path (Split-Path $$code.Source)) 'Code.exe' }; \
if (!$$runtime -or !(Test-Path -LiteralPath $$runtime)) { throw 'Could not locate the bundled VS Code runtime. Put code.cmd on PATH.' }; \
$$script = '"' + $$env:LAB_HOST_SCRIPT + '"'; \
$$process = Start-Process -FilePath $$runtime -ArgumentList $$script, '$(1)' -NoNewWindow -Wait -PassThru; \
exit $$process.ExitCode
endef
else
# Match the Snap launcher before its symlink resolves to the shared Snap executable.
define launch_host
code_cli=$$(command -v code); \
case "$$code_cli" in \
  */snap/bin/code) runtime="$$(dirname "$$code_cli")/../code/current/usr/share/code/code" ;; \
  ?*) code_cli=$$(readlink -f "$$code_cli"); runtime="$$(dirname "$$code_cli")/../code" ;; \
  *) runtime='' ;; \
esac; \
if [ ! -x "$$runtime" ]; then echo 'Could not locate the bundled VS Code runtime. Put code on PATH.' >&2; exit 1; fi; \
exec "$$runtime" .devcontainer/host/devcontainer-cli.cjs $(1)
endef
endif

check:
	node --test "$(lab_root)tests/"*.test.cjs

ollama: export LAB_MODEL := $(MODEL)
ollama: export LAB_ACTION := $(ACTION)

ollama:
	@$(if $(filter /opt/ollama-lab/,$(lab_root)),,$(error Run 'make ollama' in the VS Code devcontainer terminal))
	@node "$(lab_root).devcontainer/workspace/lab-commands.cjs"

screen: export CAD_SCREEN_APP := $(APP)
screen: export CAD_SCREEN_TARGET := $(or $(TARGET),sandbox)
screen:
	@$(if $(filter /opt/ollama-lab/,$(lab_root)),,$(error Run 'make screen' from the VS Code devcontainer terminal))
	@node "$(lab_root).devcontainer/workspace/lab-commands.cjs" screen

devcontainer:
	@$(call launch_host,open $(or $(MODE),auto))

$(cleanup_targets):
	@$(if $(filter /opt/ollama-lab/,$(lab_root)),$(error Run 'make $@' from the lab checkout in a host terminal))
	@$(if $(filter-out 0 1,$(PREVIEW)),$(error Use PREVIEW=1 to preview cleanup or omit it to run cleanup))
	@$(call launch_host,$@ $(if $(filter 1,$(PREVIEW)),--preview))

webui:
	@$(if $(filter /opt/ollama-lab/,$(lab_root)),,$(error Run 'make webui' from the VS Code devcontainer terminal))
	@node "$(lab_root).devcontainer/workspace/lab-commands.cjs" webui

n8n:
	@node "$(lab_root).devcontainer/workspace/lab-commands.cjs" n8n

recover-account: export LAB_RECOVERY_APP := $(APP)
recover-account:
	@$(if $(filter /opt/ollama-lab/,$(lab_root)),$(error Run 'make recover-account' from the lab checkout in a host terminal))
	@$(call launch_host,recover-account)

define HELP_TEXT
On the host
  make devcontainer        Prefer AMD GPU and fall back to CPU. Use MODE=gpu to require GPU or MODE=cpu for CPU only.
  make devcontainer-clean  Remove this checkout's containers, networks and workspace images. Keep downloaded models.
  make model-storage-clean Clear the known Ollama, FastFlowLM, and ComfyUI model stores after confirmation.
  make docker-clean-all    Purge ALL projects, including model and database volumes. Shows disk usage and asks once.
                           Ubuntu uses native Docker and Docker Desktop when its context exists. Windows/WSL uses Docker Desktop.
                           Start the selected engines first. Limit cleanup with PURGE_CONTEXT=default or PURGE_CONTEXT=desktop-linux.
                           All three cleanup targets accept PREVIEW=1 to show the scope without deleting anything.
  make recover-account APP=n8n
  make recover-account APP=open-webui
                           Find the local login email and set a new password.

Inside the dev container
  make check               Run local regression checks.
  make ollama              Show the model catalog and install hints, then open Open WebUI and n8n.
  make ollama MODEL=tag    Select an installed Ollama tag for terminal agents.
  make ollama ACTION=list  Show the model catalog, states and install hints.
  make ollama ACTION=install MODEL=tag
                           Download the selected Ollama tag.
  make ollama ACTION=warm MODEL=tag
                           Load the selected Ollama model into memory.
  make ollama ACTION=release MODEL=tag
                           Release the selected idle Ollama model from memory.
  make screen              Open the Sandbox desktop. APP=kicad or APP=freecad opens an app.
                           TARGET=workspace opens the main devcontainer desktop.
  make webui               Reopen Open WebUI.
  make n8n                 Reopen the n8n editor for the current model selection.
  Cline                    Open Cline in the VS Code sidebar to use local Ollama independently.
  opencode                 After make ollama, start OpenCode in this terminal. Choose a tool-capable model for coding.
  pi                       Start Pi with the selected local Ollama model.
  goose session            Start Goose CLI with the selected model and workspace file and shell tools.
  qwen                     After make ollama, start Qwen Code in this terminal with the same local Ollama model.
                           For example, run make ollama MODEL=qwen3.6:35b, then qwen.
                           The CLIs use the context from model-config/models.ollama.json. Null uses Ollama's default.
                           For screenshots, focus the Qwen prompt, press Ctrl+K then Ctrl+V to open image paste.
                           Press Ctrl+V in the paste box to attach the image to the same terminal session.
  make ollama AGENT_BROWSER=1  Enable headless Chromium for trusted previews in Qwen and Pi on localhost:5173.
                           Use a vision-capable MODEL to compare screenshots. A plain make ollama disables the browser.

Anywhere in the checkout
  make help                Show these commands.
endef

help:
	@$(info $(HELP_TEXT))
