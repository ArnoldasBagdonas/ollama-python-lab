.PHONY: benchmark check help devcontainer devcontainer-undo devcontainer-clean docker-clean-all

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
	python app/benchmark.py --mode $(or $(MODE),cpu) $(ARGS)

check:
	python -m unittest discover -s tests

devcontainer:
	@$(call launch_host,open $(or $(MODE),gpu))

devcontainer-undo:
	@$(call launch_host,undo)

devcontainer-clean:
	@$(call launch_host,devcontainer-clean)

docker-clean-all:
	@$(call launch_host,docker-clean-all)

define HELP_TEXT
On the host
  make devcontainer        Open the AMD GPU workspace in the current VS Code window. Use MODE=cpu for CPU only.
  make devcontainer-undo   Restore the Docker backend settings changed by setup.
  make devcontainer-clean  Remove this checkout's containers, networks and workspace images. Keep downloaded models.
  make docker-clean-all    After confirmation, purge ALL projects on the selected Docker engine, including model and database volumes.
                           Cleanup uses default on Ubuntu and desktop-linux on Windows/WSL. Override with PURGE_CONTEXT.

Inside the dev container
  make benchmark           Run the full suite. MODE=cpu (default), MODE=gpu or MODE=both.
  make check               Run the Python tests.

  Example: make benchmark MODE=both ARGS="--model gemma3:270m-it-qat --case reasoning_discount"

Anywhere in the checkout
  make help                Show these commands.

For all benchmark flags, run make benchmark ARGS=--help inside the container.
endef

help:
	@$(info $(HELP_TEXT))
