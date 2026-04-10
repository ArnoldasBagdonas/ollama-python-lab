# OpenClaw Ubuntu VM Lab Guide

This guide provides a step-by-step lab for exploring OpenClaw as an assistant on a fresh Ubuntu VirtualBox VM. It focuses on getting OpenClaw running, using it as an assistant, and understanding its strengths.

---

## What You Are Building

OpenClaw’s onboarding flow sets up a Gateway, config/auth, workspace defaults, and lets you chat through the dashboard—no need to configure Telegram/Slack/etc. on day one. On Linux, the Gateway is supported, and Node.js is recommended over Bun. OpenClaw also recommends a large context window (Ollama: at least 64k tokens for agent workloads).

---

## Before You Start: VM Requirements

- **Give the VM as much RAM as possible**
- **Provide ample disk space**
- **Do not expect high performance from a tiny VM**
- **If local models are slow, treat this as a lab, not production**

OpenClaw and Ollama agent workflows are resource-hungry. Large-context workloads need at least 64k tokens.

---

## Step-by-Step Setup

### Step 1: Update Ubuntu

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y curl git build-essential ca-certificates curl git
```

### Step 2: Install Ollama

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama --version
```

### Step 3: Start Ollama

```bash
ollama serve
```

If Ollama is already running as a service, this may not be necessary. To confirm Ollama works, in another terminal run:

```bash
ollama run gemma3
```

You are testing your local model runtime. If this fails, OpenClaw will not work.

### Step 4: Install Node.js (Recommended for Gateway)

```bash
curl -fsSL https://deb.nodesource.com/setup_24.x | sudo -E bash -
sudo apt install -y nodejs
node -v
npm -v
```

### Step 5: Install OpenClaw

```bash
curl -fsSL https://openclaw.ai/install.sh | bash
openclaw --version
```

### Step 6: Run Onboarding

```bash
openclaw onboard
```

**Wizard answers for first lab:**

- Gateway mode: local
- Channel setup: skip
- Telegram/Slack/WhatsApp: skip
- Remote deployment: no
- Dashboard/local access: yes

Local onboarding writes `gateway.mode="local"` into config.

### Step 7: Open Dashboard & Chat

```bash
openclaw dashboard
```

This opens the Control UI in your browser for chat without extra setup.

---

## Using OpenClaw as an Assistant

OpenClaw is best for assistant-style tasks, not coding-agent tasks. Start with these prompts:

### Example 1: Personal Briefing

**Prompt:**

> Give me a structured daily briefing template I can use each morning. Include priorities, calendar review, risks, follow-ups, and one reflection question.

**Teaches:** Structured assistant, formatting, workflow design.

### Example 2: Research Assistant

**Prompt:**

> I want you to act as a research assistant. When I give you a topic, return:
> 1. a short overview,
> 2. key questions,
> 3. what I should verify,
> 4. possible blind spots,
> 5. a next-step checklist.
> Start with: local AI assistants for personal knowledge management

**Teaches:** Decomposition, research framing, assistant-style output.

### Example 3: Workspace/Process Helper

**Prompt:**

> Help me design a weekly review process for a solo technical consultant. Keep it lightweight, practical, and repeatable in under 30 minutes.

**Teaches:** Process design, practical operational assistance.

### Example 4: Decision Support

**Prompt:**

> Compare three ways to use a local AI assistant in daily work:
> - personal notes summarization
> - research triage
> - message drafting
> For each, tell me effort, benefit, and common failure modes.

**Teaches:** Decision framing, tradeoff analysis.

---

## Exploring Tool-Oriented Assistant Use

OpenClaw supports plugins like web search and fetch, and its browser docs describe an isolated browser surface for agent automation and verification.

### Example 5: Search-and-Summarize Workflow

**Prompt:**

> Research the topic: open-source personal assistants for local use.
> Return:
> - 5 categories of tools
> - pros and cons of each category
> - what a beginner should try first
> - where evaluations usually go wrong

### Example 6: Verification-First Assistant

**Prompt:**

> When answering me, separate:
> - facts
> - assumptions
> - open questions
> - recommended next checks
> Use that format for: setting up a useful local AI workflow on Ubuntu

---

## Where OpenClaw Stores Its Local Setup

OpenClaw stores state outside the repo:

- `~/.openclaw/workspace`
- `~/.openclaw/openclaw.json`

Inspect with:

```bash
ls -la ~/.openclaw
ls -la ~/.openclaw/workspace
cat ~/.openclaw/openclaw.json
```

---

## Reconfiguring Without Reinstalling

You do not need to reinstall OpenClaw every time you want to adjust your setup.
Use the built-in configuration flow to update the parts you need, one section at a time.

```bash
openclaw configure
openclaw agents add <name>
```

Do not add agents until your baseline flow works.

### Why this matters

openclaw configure is not a one-way setup wizard. It is a section-based editor. After you finish one section, OpenClaw returns to Select sections to configure. That is normal. It is not stuck. You simply choose the next section or select Continue when you are done.

For a first local setup, the cleanest order is:

1. Workspace
2. Model
3. Gateway
4. Daemon
5. Health check
6. Continue

This order keeps the setup simple and reduces debugging.

*1. Workspace*

Start by confirming where OpenClaw stores its working files.

Typical default:

/home/<your-user>/.openclaw/workspace

Use the default workspace path unless you have a specific reason to change it.

Why this is the right first step:

- it gives OpenClaw a standard working location
- it keeps your setup aligned with the default documentation
- it avoids mixing agent files with other directories too early

After you confirm the path, OpenClaw writes the workspace settings and returns you to the section menu.

*2. Model*

Next, configure the model provider and default model.

For a local Ubuntu setup with Ollama, the typical choices are:

- Model/auth provider: Ollama
- Ollama base URL: http://127.0.0.1:11434
- Ollama mode: Local
- Default model: ollama/gemma3:latest

Why this is a good baseline:

- it keeps everything local
- it avoids unnecessary cloud setup
- it gives you one working model instead of several untested ones
- gemma3 is a reasonable first model for assistant-style exploration

Do not overconfigure the model picker at the start. One working model is enough.

*3. Gateway*

The Gateway is what powers the local Control UI and the connection between the UI and the assistant.

For a first local setup, use conservative defaults:

- Gateway port: 18789
- Gateway bind mode: Loopback (Local only)
- Gateway auth: Token
- Tailscale exposure: Off
- Gateway token source: Generate/store plaintext token
- Gateway token: leave blank to auto-generate

Why these choices work well:

- 18789 is the standard default and usually does not need to be changed
- Loopback binds to 127.0.0.1, so the Gateway is only reachable from the same machine
- Token is the simplest and most practical auth method for a local setup
- Off keeps remote exposure disabled
- auto-generating the token is safer than inventing your own weak token

If the token field says blank to generate, do exactly that: leave it empty and press Enter.


*4. Daemon*

The daemon section controls the background service.

This is worth configuring because it removes friction. Without a managed service, you may need to start parts of OpenClaw manually each time.

What to do:

- configure the daemon after Workspace, Model, and Gateway are already set
- accept the background-service setup if you want OpenClaw to behave more like a stable local service

Why this helps:

- fewer manual startup steps
- more reliable local usage
- easier day-to-day testing

Do not configure channels, plugins, or skills before this unless you have a clear reason.


*5. Health check*

Health check is the verification step.

It confirms that the important parts of your setup are working together, such as:

- the configured agent
- the session store
- the Gateway
- the local UI connection

You may first see an information screen showing items like:

- default agent
- heartbeat interval
- session store path
- recent session entries

This is not a configuration screen. It is just status output. Continue past it.

Use Health check to confirm the baseline works before adding more features.


6. Continue

Select Continue when the core configuration is done.

A successful result usually looks like this in plain terms:

- the Web UI has a local address, such as http://127.0.0.1:18789/
- the Gateway WebSocket endpoint is listed
- the Gateway is marked as reachable
- configuration is complete

This means the minimal local setup is working.

It does not mean every optional feature is configured. It simply means your core assistant path is ready.

---

## Common Failure Points in a VM

1. **Local model too weak/slow** (large context is resource-hungry)
2. **Gateway/runtime issues** (Node recommended, Bun not recommended)
3. **Config damage from manual edits** (missing `gateway.mode`)
4. **Search/browser expectations** (needs proper tool config)
5. **Tiny disk allocation** (models require real storage)

---

## Day 1 Exploration Plan

**Session A: Prove the stack starts**

```bash
ollama --version
openclaw --version
ollama serve
ollama run gemma3
openclaw onboard
openclaw dashboard
```

**Session B: Use as an assistant**

Try these prompts:

- Build me a weekly planning template for a one-person software business.
- Act as a research assistant. Give me a framework for evaluating local AI tools.
- Help me turn a vague idea into a concrete project plan with risks, milestones, and assumptions.

**Session C: Inspect state**

```bash
cat ~/.openclaw/openclaw.json
ls -la ~/.openclaw/workspace
```

This gives you install confidence, first assistant experience, and config awareness. That is enough for day 1.

---

## What OpenClaw Is Good For

- Structured thinking
- Research planning
- Information triage
- Recurring personal workflows
- Assistant behavior across channels (later)
- Controlled browser/search-assisted tasks (when configured)

**Do not evaluate it as a coding agent replacement.**

---

## Documentation Feedback

If you encounter incorrect, outdated, or confusing documentation, submit feedback only when it is specific and actionable, using the documented POST endpoint for the current page path.

---

## Copy-Paste Setup Block

Use this block in your Ubuntu VM:

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y curl git build-essential ca-certificates

curl -fsSL https://ollama.com/install.sh | sh
ollama --version

curl -fsSL https://deb.nodesource.com/setup_24.x | sudo -E bash -
sudo apt install -y nodejs
node -v
npm -v

curl -fsSL https://openclaw.ai/install.sh | bash
openclaw --version
```

Then start the lab:

```bash
ollama serve

# In another terminal:
ollama run gemma3
openclaw onboard
openclaw dashboard
```

---

## Recommendation

**Do not configure Telegram, Slack, or browser automation yet.**

First, prove that:

- Ollama runs
- OpenClaw installs
- Onboarding completes
- Dashboard chat works
- You get useful assistant-style outputs

After that, expand.


## Logging and Live Troubleshooting

When OpenClaw appears unresponsive, do not guess. Check the live logs first.

For a local Ubuntu setup, the gateway log is typically written to:

```
/tmp/openclaw/openclaw-YYYY-MM-DD.log
```

The fastest way to inspect it is:

```
openclaw logs --follow
```

This tails the current log file in real time. Leave it running in one terminal, then reproduce the problem from the dashboard in your browser.

You can also inspect the log file directly:

```
ls -lah /tmp/openclaw
tail -n 200 /tmp/openclaw/openclaw-$(date +%F).log
tail -f /tmp/openclaw/openclaw-$(date +%F).log
```

**Why this matters:**

- it tells you whether the Gateway actually started
- it shows whether the web UI connected over WebSocket
- it shows whether the browser control service started
- it exposes model/runtime failures that the UI may only show as a vague hang

**Useful companion checks:**

```
openclaw status
openclaw status --all
openclaw gateway probe
openclaw gateway status
openclaw doctor
```

**How to read the logs:**

- If you see the Gateway start, bind to 127.0.0.1, and report ready, the local service is up.
- If you see webchat connected, the dashboard reached the Gateway.
- If you see browser control listening on a local port, the browser control layer started.
- If you see model errors, timeouts, or provider rejections, the problem is usually not the browser. It is usually the model or session state.

Do not confuse “dashboard opened” with “assistant path works.” The UI can load while the model or agent runtime is still broken.

## Clearing a Stale or Corrupted Session

Sometimes OpenClaw starts correctly, the dashboard connects, and the model is configured, but the current chat session is still broken.

Typical signs include:

- repeated reconnects in the dashboard
- messages that never complete
- warnings about orphaned user messages
- stale session lock files
- behavior that continues even after fixing the model configuration

This usually means the session store contains stale or inconsistent state.

Stop the gateway, remove the stale session store, start it again.

```sh
systemctl --user stop openclaw-gateway
cp -r ~/.openclaw/agents/main/sessions ~/.openclaw/agents/main/sessions.bak
rm -f ~/.openclaw/agents/main/sessions/sessions.json
rm -f ~/.openclaw/agents/main/sessions/*.jsonl.lock
systemctl --user start openclaw-gateway
```


Then reopen the dashboard in a fresh tab and test with a trivial prompt such as:

```
hello
```

Also check whether Ollama is actually alive
```sh
ollama list
ollama ps
ollama run gemma4 "Say hello in one sentence."
```

**Why this works:**

- it clears stuck session history
- it removes dead lock files
- it forces OpenClaw to create a fresh session state
- it prevents old broken turns from contaminating the next test

Do not do this as your first troubleshooting step. Use it after you confirm the Gateway is healthy and the model runtime itself works.

Also note: deleting stale session state is different from reinstalling OpenClaw. Reinstalling rarely fixes a bad live session.

## Model Selection for a Small Ubuntu VM

Model choice matters more than most first-time users expect.

A model can be:

- technically installed
- able to answer simple prompts in Ollama
- but still be a poor fit for OpenClaw assistant workflows

This is especially true in a small VirtualBox VM.

**Practical rule**

Do not pick a model only because it runs. Pick one that is:

- small enough for your VM
- fast enough to be usable
- stable enough for assistant-style tasks
- compatible with the way OpenClaw uses the model

**What to test first**

On a constrained VM, start with one lightweight model and prove that it works well enough before trying larger ones.

**Suggested workflow:**

- pull one candidate model
- test it directly in Ollama
- set it in openclaw configure
- restart the Gateway
- test again from the dashboard

**Example:**

```sh
ollama pull qwen2.5:3b-instruct
ollama run qwen2.5:3b-instruct "Give me a structured daily briefing template."
openclaw configure
systemctl --user restart openclaw-gateway
openclaw logs --follow
```

**Why this matters**

A model that is too large can make OpenClaw feel broken when it is only slow.

A model that is too weak can make OpenClaw look unreliable when the real problem is poor model quality.

A model that does not support the required interaction pattern can fail in ways that look like browser or UI issues, even though the Gateway is working correctly.

**Recommended approach for learning**

For a learning lab on a modest VM:

- start with a lighter instruct model
- prefer one known-good default over multiple experiments
- change only one variable at a time
- do not mix old sessions with a newly selected model
- restart the Gateway after model changes

**Avoid these mistakes**

- Do not assume that a model is suitable just because `ollama run <model>` works once.
- Do not keep switching models while reusing a broken or stale session.
- Do not judge OpenClaw based on an oversized model that your VM cannot run comfortably.
- Do not optimize for the smallest possible model if it makes responses too weak to be useful.

For day 1, the goal is not to find the perfect model. The goal is to find one model that is fast enough, stable enough, and good enough to let you explore OpenClaw’s assistant workflow without constant debugging.
