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
$$runtimes = @(Get-Command code.cmd -CommandType Application -All -ErrorAction SilentlyContinue | ForEach-Object { Join-Path (Split-Path (Split-Path $$_.Source)) 'Code.exe' }); \
if ($$env:LOCALAPPDATA) { $$runtimes += Join-Path $$env:LOCALAPPDATA 'Programs\Microsoft VS Code\Code.exe' }; \
if ($$env:ProgramFiles) { $$runtimes += Join-Path $$env:ProgramFiles 'Microsoft VS Code\Code.exe' }; \
if ($${env:ProgramFiles(x86)}) { $$runtimes += Join-Path $${env:ProgramFiles(x86)} 'Microsoft VS Code\Code.exe' }; \
$$runtime = $$runtimes | Where-Object { Test-Path -LiteralPath $$_ -PathType Leaf } | Select-Object -First 1; \
if (!$$runtime) { throw 'Could not find desktop VS Code. Install it or add its bin directory to PATH.' }; \
$$script = '"' + $$env:LAB_HOST_SCRIPT + '"'; \
$$process = Start-Process -FilePath $$runtime -ArgumentList $$script, '$(1)' -NoNewWindow -Wait -PassThru; \
exit $$process.ExitCode
endef
else
# The Snap launcher can resolve through /usr/bin/snap to the snapd executable.
define launch_host
for code_cli in "$$(command -v code)" /usr/share/code/bin/code /usr/lib/code/bin/code /snap/bin/code; do \
	[ -x "$$code_cli" ] || continue; \
	resolved=$$(readlink -f "$$code_cli") || continue; \
	case "$$resolved" in \
		*/snap|*/snapd/snapd) runtime=/snap/code/current/usr/share/code/code ;; \
		*/bin/code) runtime="$${resolved%/bin/code}/code" ;; \
		*) continue ;; \
	esac; \
	[ -x "$$runtime" ] || continue; \
	case "$$code_cli" in /*) ;; *) code_cli="$$PWD/$$code_cli" ;; esac; \
	LAB_VSCODE_CLI="$$code_cli" exec "$$runtime" .devcontainer/host.cjs $(1); \
done; \
echo 'Could not find desktop VS Code. Install it or add its bin directory to PATH.' >&2; \
exit 1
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
  make check-3d            Run the reconstruction contracts, policy and native CAD tests.
  make regression-3d       Replay the photographic and known-truth fixtures.
  make benchmark-3d-smoke  Verify local model vision and tool calling without pulling models.
  make benchmark-3d        Run the local strategy matrix. See docs/views3d.md.
  make help                Show these commands.
endef

help:
	@$(info $(HELP_TEXT))

.PHONY: check-3d regression-3d benchmark-3d benchmark-3d-smoke evaluate-3d

VIEWS3D_PYTHON ?= $(or $(wildcard /opt/views3d/bin/python),python3)
VIEWS3D_SUPPLIED_IMAGE = $(lab_root)benchmarks/views3d/fixtures/armchairs-supplied.jpeg
VIEWS3D_IMAGE ?= $(VIEWS3D_SUPPLIED_IMAGE)
VIEWS3D_REFERENCE ?= $(if $(filter $(VIEWS3D_SUPPLIED_IMAGE),$(VIEWS3D_IMAGE)),$(lab_root)benchmarks/views3d/fixtures/armchairs-supplied-evaluation.json)
VIEWS3D_RESULTS ?= benchmark-artifacts
VIEWS3D_BENCHMARK = $(lab_root)benchmarks/views3d
views3d_python = OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH="$(lab_root)packages/views3d/src" "$(VIEWS3D_PYTHON)"

check-3d:
	$(views3d_python) -m unittest discover -s "$(lab_root)tests/views3d" -v

regression-3d:
	$(views3d_python) "$(VIEWS3D_BENCHMARK)/regression.py" --output "$(VIEWS3D_RESULTS)/armchair"
	$(views3d_python) "$(VIEWS3D_BENCHMARK)/synthetic.py" --output "$(VIEWS3D_RESULTS)/synthetic"
	$(views3d_python) "$(VIEWS3D_BENCHMARK)/straight_chair.py" --output "$(VIEWS3D_RESULTS)/straight-chair"

benchmark-3d:
	$(views3d_python) "$(VIEWS3D_BENCHMARK)/benchmark.py" --image "$(VIEWS3D_IMAGE)" --output "$(VIEWS3D_RESULTS)/matrix" \
		--strategy "$(or $(STRATEGY),$(if $(MODEL),gpu,matrix))" $(if $(MODEL),--model "$(MODEL)") \
		--geometry-authoring "$(or $(GEOMETRY_AUTHORING),seating)" $(if $(filter 1,$(HYBRID_CROP)),--hybrid-crop) \
		--runs "$(or $(RUNS),3)" --residency "$(or $(RESIDENCY),mixed)" --attempts "$(or $(ATTEMPTS),4)" $(if $(TIMEOUT),--timeout "$(TIMEOUT)") $(if $(REQUEST_TIMEOUT),--request-timeout "$(REQUEST_TIMEOUT)") \
		--patience "$(or $(PATIENCE),3)" --min-improvement "$(or $(MIN_IMPROVEMENT),0.10)" $(if $(RESUME),--resume)
	$(if $(filter seating,$(or $(GEOMETRY_AUTHORING),seating)),$(views3d_python) "$(VIEWS3D_BENCHMARK)/refine_photo_edges.py" --trials "$(VIEWS3D_RESULTS)/matrix" --output "$(VIEWS3D_RESULTS)/photo-refined" $(if $(RESUME),--resume))

benchmark-3d-smoke:
	$(views3d_python) "$(VIEWS3D_BENCHMARK)/provider_smoke.py" --output "$(VIEWS3D_RESULTS)/provider-smoke"

evaluate-3d:
	$(views3d_python) "$(VIEWS3D_BENCHMARK)/evaluate.py" "$(or $(patsubst %/matrix.json,%,$(wildcard $(VIEWS3D_RESULTS)/photo-refined/matrix.json)),$(VIEWS3D_RESULTS)/matrix)" $(if $(VIEWS3D_REFERENCE),--reference "$(VIEWS3D_REFERENCE)")
