const fs = require('node:fs');
const net = require('node:net');
const path = require('node:path');
const { createHash, randomUUID } = require('node:crypto');
const { spawn, execFileSync } = require('node:child_process');
const readline = require('node:readline');
const { Readable } = require('node:stream');
const { setTimeout: sleep } = require('node:timers/promises');
const { configureCadProfiles } = require('./cad-clients.cjs');
const { transferProgress } = require('./download-progress.cjs');
const { STATE, VENV, OLLAMA, api, inventory, tag, cappedContext } = require('./models.cjs');
const { printInventory, choose } = require('./model-menu.cjs');

const webUI = { service: 'webui', name: 'Open WebUI', url: 'http://127.0.0.1:3000' };
const screen = { service: 'cad-screen', name: 'Sandbox CAD desktop',
    url: 'http://127.0.0.1:6080/vnc.html?autoconnect=true' };
const workspaceScreen = { service: 'workspace-cad-screen', name: 'Workspace CAD desktop',
    url: 'http://127.0.0.1:6081/vnc.html?autoconnect=true' };
const n8n = { service: 'n8n', name: 'n8n', url: 'http://127.0.0.1:5678' };
const n8nModel = 'ollama-lab-n8n:current';
const log = STATE + '/server.log';
const data = STATE + '/data';

async function ready(endpoint) {
    try {
        const response = await fetch(endpoint, { signal: AbortSignal.timeout(2000) });
        await response.body?.cancel();
        return response.ok;
    } catch {
        return false;
    }
}

async function startCad() {
    const endpoint = 'http://127.0.0.1:8765/health';
    if (await ready(endpoint)) return;
    const fd = fs.openSync(path.join(STATE, 'cad-server.log'), 'a');
    try {
        spawn('flock', ['-n', '-F', path.join(STATE, 'cad-server.lock'), '/usr/local/bin/python',
            path.join(__dirname, 'cad/server.py'), 'http'], {
            detached: true, stdio: ['ignore', fd, fd],
        }).unref();
    } finally { fs.closeSync(fd); }
    for (let tries = 0; tries < 40; tries++) {
        if (await ready(endpoint)) return;
        await sleep(250);
    }
    throw Error('Lab CAD MCP did not start. See ' + path.join(STATE, 'cad-server.log'));
}

async function startWebUI() {
    execFileSync('mountpoint', ['-q', STATE]);
    const executable = VENV + '/bin/open-webui';
    if (!fs.existsSync(VENV + '/.installed') || !fs.existsSync(executable)) {
        throw Error('Rebuild the devcontainer to finish Open WebUI setup.');
    }
    await api('version');
    if (await ready(webUI.url + '/ready')) return;
    fs.mkdirSync(data, { mode: 0o700, recursive: true });
    console.log('Starting Open WebUI. Startup log:', log);
    const fd = fs.openSync(log, 'a');
    const child = spawn('flock', ['-n', '-F', '-E', '75', STATE + '/server.lock',
        executable, 'serve', '--host', '127.0.0.1', '--port', '3000'], {
        detached: true, cwd: data, stdio: ['ignore', fd, fd],
        env: {
            ...process.env, DATA_DIR: data, OLLAMA_BASE_URL: OLLAMA,
            ENABLE_OPENAI_API: 'false', ENABLE_VERSION_UPDATE_CHECK: 'false',
            EMBEDDING_ENGINE: 'ollama', EMBEDDING_MODEL: 'nomic-embed-text',
        },
    });
    fs.closeSync(fd);
    child.unref();
    const deadline = Date.now() + 300000;
    while (Date.now() < deadline) {
        if (await ready(webUI.url + '/ready')) return;
        // Exit 75 means another launcher owns the lock and is starting WebUI.
        if (child.signalCode || (child.exitCode !== null && child.exitCode !== 75)) {
            throw Error('Open WebUI exited. See ' + log);
        }
        await sleep(1000);
    }
    throw Error('Open WebUI did not become ready. See ' + log);
}

async function pull(model) {
    console.log('Ollama: downloading', model);
    const response = await fetch(OLLAMA + '/api/pull', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ model, stream: true }),
    });
    const lines = readline.createInterface({ input: Readable.fromWeb(response.body) });
    let status;
    let previous;
    let lastPrinted = 0;
    for await (const line of lines) {
        if (!line.trim()) continue;
        const { status: state, completed, total, error } = JSON.parse(line);
        if (error || !response.ok) throw Object.assign(Error(error || response.statusText), { status: response.status });
        const progress = transferProgress(completed, total);
        const text = progress ? state + '  ' + progress : state;
        const now = Date.now();
        if (text !== previous && (state !== status || (progress && completed === total) || now - lastPrinted >= 1000)) {
            console.log('Ollama:', text);
            previous = text;
            lastPrinted = now;
        }
        status = state;
    }
    if (status !== 'success') throw Error('Incomplete download for ' + model);
}

function replaceFile(file, createTemporary) {
    const temporary = file + '.' + randomUUID();
    try {
        createTemporary(temporary);
        fs.renameSync(temporary, file);
    } finally { fs.rmSync(temporary, { force: true }); }
}

function publishClientSettings(directory, openCode, qwen, piModels, goose) {
    const profiles = path.join(directory, 'client-profiles');
    const files = { 'opencode.json': openCode, 'qwen.json': qwen, 'pi-models.json': piModels,
        'pi-mcp.json': { mcpServers: qwen.mcpServers || {} }, 'goose.yaml': goose };
    const revision = createHash('sha256').update(JSON.stringify(files)).digest('hex');
    const destination = path.join(profiles, revision);
    fs.mkdirSync(destination, { recursive: true });
    for (const [name, settings] of Object.entries(files)) {
        replaceFile(path.join(destination, name), tmp => {
            fs.writeFileSync(tmp, JSON.stringify(settings, null, 2) + '\n', { flag: 'wx' });
        });
    }

    // Seed the pointer before migrating an existing OpenCode file so readers always see valid JSON.
    const selected = path.join(profiles, 'selected');
    const selectRevision = tmp => fs.symlinkSync(revision, tmp);
    if (!fs.existsSync(selected)) replaceFile(selected, selectRevision);
    const openCodeDirectory = path.join(directory, 'opencode');
    fs.mkdirSync(openCodeDirectory, { recursive: true });
    replaceFile(path.join(openCodeDirectory, 'opencode.json'), tmp => {
        fs.symlinkSync('../client-profiles/selected/opencode.json', tmp);
    });
    replaceFile(selected, selectRevision);
}

async function configureCodingClients(directory, { model, capabilities, limit, activeContext }) {
    const vision = capabilities.includes('vision');
    const definition = {
        capabilities: {
            tools: capabilities.includes('tools'),
            input: vision ? ['text', 'image'] : ['text'],
        },
    };
    if (limit) {
        // Ollama's /v1 API reads num_ctx from the model. FROM reuses the installed weights.
        // Keep one managed tag per source, refreshed even if the source was re-pulled.
        const sourceId = createHash('sha256').update(model).digest('hex').slice(0, 24);
        const profile = 'ollama-lab-opencode:' + sourceId;
        await api('create', { model: profile, from: model, parameters: { num_ctx: limit }, stream: false });
        definition.modelID = profile;
    }
    const context = activeContext || limit;
    if (context) definition.limit = { context };
    const baseURL = OLLAMA + '/v1';
    const openCode = {
        model: 'ollama/' + model,
        providers: { ollama: { settings: { baseURL }, models: { [model]: definition } } },
    };
    const provider = {
        id: definition.modelID ?? model, name: model, baseUrl: baseURL, envKey: 'OLLAMA_LAB_QWEN_KEY',
        generationConfig: { contextWindowSize: context || undefined, modalities: { image: vision } },
    };
    const qwen = {
        security: { auth: { selectedType: 'openai' } },
        env: { OLLAMA_LAB_QWEN_KEY: 'ollama' },
        model: { name: provider.id },
        modelProviders: { openai: [provider] },
    };
    if (process.env.AGENT_BROWSER === '1') {
        qwen.mcpServers = {
            playwright: {
                command: 'playwright-mcp',
                // Docker's default seccomp profile blocks Chromium's nested namespace sandbox.
                args: ['--headless', '--isolated', '--no-sandbox', '--executable-path=/usr/bin/chromium-headless-shell',
                    '--output-dir=/workspace/.qwen/browser-output'],
            },
        };
        console.log('Qwen Code and Pi browser tools enabled. Use /mcp in a new session to check the connection.');
    }
    const piModel = { id: provider.id, name: model, input: definition.capabilities.input };
    if (context) {
        piModel.contextWindow = context;
        piModel.maxTokens = Math.max(1, Math.min(16384, Math.floor(context / 2)));
    }
    const piModels = { providers: { ollama: {
        baseUrl: baseURL, api: 'openai-completions', apiKey: 'ollama', models: [piModel],
    } } };
    // Goose's Ollama provider sends completions through /v1, so use the same managed tag.
    const goose = {
        active_provider: 'ollama',
        providers: { ollama: { enabled: true, configured: true, model: provider.id } },
        OLLAMA_HOST: OLLAMA,
        extensions: {
            developer: { enabled: true, type: 'builtin', name: 'developer', description: 'Workspace file and shell tools' },
        },
    };
    if (context) goose.GOOSE_INPUT_LIMIT = context;
    configureCadProfiles(openCode, qwen, goose);
    publishClientSettings(directory, openCode, qwen, piModels, goose);
    console.log('Run pi, opencode, qwen or goose session to use', model);
    if (!definition.capabilities.tools) console.log('For coding tasks, select a model with Ollama tool support.');
    // Qwen Code 0.29.10 pads its first prompt estimate by 20,000 tokens.
    if (context && context <= 20000) {
        console.warn('Qwen Code may return an empty first reply at this context. Use a tool-capable model with at least 32768 context tokens.');
    }
    return provider.id;
}

function seedCadProfiles(directory = STATE) {
    const current = path.join(directory, 'client-profiles', 'selected');
    const read = filename => {
        const file = path.join(current, filename);
        return fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, 'utf8')) : {};
    };
    const openCode = read('opencode.json');
    const qwen = read('qwen.json');
    const goose = read('goose.yaml');
    configureCadProfiles(openCode, qwen, goose);
    publishClientSettings(directory, openCode, qwen, read('pi-models.json'), goose);
}

async function preload(directory = STATE, config = inventory()) {
    const requested = process.env.WEBUI_MODEL?.trim() ? tag(process.env.WEBUI_MODEL) : null;
    const installed = new Set((await api('tags')).models.map(m => tag(m.model || m.name)));
    const loaded = new Set((await api('ps')).models.map(m => tag(m.name || m.model)));
    printInventory(config, installed, loaded);
    const selected = await choose(config, installed, requested);
    for (const name of selected) {
        try {
            await pull(name);
            installed.add(name);
        } catch (error) {
            if (requested || error.status !== 404) throw error;
            console.warn('Ollama:', name, error.message);
        }
    }
    if (selected.length) console.log('Refresh an existing Open WebUI tab to see new downloads.');
    const model = (requested ? [requested] : config.startup).find(name => installed.has(name));
    if (!model) return console.log('Ollama: no matching model installed. Skipping preload.');
    const info = await api('show', { model });
    if (!info.capabilities?.includes('completion')) throw Error(model + ' is not a chat model.');
    console.log('Ollama: loading installed model', model, 'into memory …');
    const configured = config.context.get(model.toLowerCase());
    const limit = configured && cappedContext(configured, info.model_info);
    try {
        await api('generate', { model, prompt: '', stream: false, keep_alive: '30m',
            ...(limit ? { options: { num_ctx: limit } } : {}) });
    } catch (error) {
        console.error('Ollama: could not preload', model, error.message);
        console.error('If memory is insufficient, lower the model\'s context in model_settings in models.gpu.json or choose another model in WebUI.');
        process.exitCode = 1;
        return;
    }
    const active = (await api('ps')).models.find(m => (m.name || m.model) === model);
    console.log('Ollama: %s is ready. Context: %s', model, active?.context_length ?? 'unknown');
    let selectedModel;
    try {
        selectedModel = await configureCodingClients(directory,
            { model, capabilities: info.capabilities, limit, activeContext: active?.context_length });
    } catch (error) {
        console.error('Coding client configuration failed:', error.message);
        process.exitCode = 1;
        return;
    }
    try {
        // The workflow uses a stable tag. Ollama shares the model weights when copying a tag.
        if (selectedModel !== n8nModel) await api('copy', { source: selectedModel, destination: n8nModel });
        console.log('n8n starter workflow model:', model);
    } catch (error) {
        console.error('Could not update the n8n starter workflow model:', error.message);
        process.exitCode = 1;
    }
}

async function openBrowser({ service, name, url }) {
    if (!process.env.VSCODE_IPC_HOOK_CLI) return console.log(name + ':', url);
    const deadline = Date.now() + 20000;
    while (Date.now() < deadline) {
        const socket = net.connect('\0ollama-lab-' + service + '-' + process.getuid());
        socket.setTimeout(30000, () => socket.destroy(Error('VS Code browser timed out.')));
        try {
            for await (const line of readline.createInterface({ input: socket })) {
                const message = JSON.parse(line);
                if (message.error) throw Error(message.error);
                if (message.url) console.log(name + ':', message.url);
                if (message.opened) return;
            }
            throw Error('VS Code did not confirm opening the browser.');
        } catch (error) {
            if (error.code !== 'ECONNREFUSED') throw error;
            await sleep(250);
        } finally {
            socket.destroy();
        }
    }
    throw Error('Reload VS Code to activate its browser bridge. Editor URL: ' + url);
}

async function openN8n() {
    const deadline = Date.now() + 30000;
    while (Date.now() < deadline) {
        if (await ready(n8n.url + '/healthz/readiness')) return openBrowser(n8n);
        await sleep(1000);
    }
    throw Error('n8n did not become ready. Rebuild the devcontainer if this is the first run after updating the lab.');
}

function register(script, options = {}) {
    execFileSync('flock', [STATE + '/install.lock', VENV + '/bin/python', path.join(__dirname, script)], {
        stdio: 'inherit', cwd: data, env: { ...process.env, DATA_DIR: data, ...options },
    });
}

async function openCadDesktop(target = 'sandbox', app = '') {
    if (!['sandbox', 'workspace'].includes(target)) throw Error('Use TARGET=sandbox or TARGET=workspace.');
    if (!['', 'freecad', 'kicad'].includes(app)) throw Error('Use APP=freecad or APP=kicad.');
    if (target === 'workspace') {
        execFileSync('bash', [path.join(__dirname, 'cad/screen.sh')], {
            stdio: 'inherit', env: { ...process.env, CAD_SCREEN_APP: app, CAD_SCREEN_PORT: '6081' },
        });
        return openBrowser(workspaceScreen);
    }
    const key = fs.readFileSync(process.env.LAB_SANDBOX_KEY || '/run/sandbox/key', 'utf8').trim();
    const authorization = 'Bearer ' + key;
    const base = 'http://sandbox:8000';
    const deadline = Date.now() + 15000;
    let response;
    while (Date.now() < deadline) {
        response = await fetch(base + '/health', {
            headers: { authorization }, signal: AbortSignal.timeout(2000),
        }).catch(() => undefined);
        await response?.body?.cancel();
        if (response?.ok) break;
        await sleep(500);
    }
    if (!response?.ok) throw Error('The sandbox terminal is unavailable. Rebuild or reopen the devcontainer.');
    response = await fetch(base + '/execute?wait=25&tail=8', {
        method: 'POST', headers: { authorization, 'Content-Type': 'application/json' },
        body: JSON.stringify({ command: app ? `CAD_SCREEN_APP=${app} cad-screen` : 'cad-screen', cwd: '/sandbox' }),
        signal: AbortSignal.timeout(30000),
    });
    const result = await response.json();
    if (!response.ok || result.exit_code !== 0) {
        const output = result.detail || result.output;
        throw Error('Sandbox CAD desktop could not start.' + (output ? ' ' + JSON.stringify(output).slice(0, 1000) : ''));
    }
    if (!await ready(screen.url)) throw Error('The sandbox desktop started but the VS Code preview is unavailable.');
    return openBrowser(screen);
}

function registerMachines() {
    if (process.env.LAB_SANDBOX_KEY) register('register-sandbox.py');
    if (process.env.LAB_VIEWS3D_KEY) register('register-views3d.py');
}

async function main(action) {
    if (action === 'n8n') return openN8n();
    if (action === 'screen') return openCadDesktop(process.env.CAD_SCREEN_TARGET, process.env.CAD_SCREEN_APP);
    if (action === 'npu') {
        const { runNpu } = require('./npu.cjs');
        await runNpu();
        await startCad();
        await startWebUI();
        registerMachines();
        register('register-cad.py', { LAB_REGISTER_NPU: '1' });
        return openBrowser(webUI);
    }
    const reopenWebUI = action === 'webui';
    if (reopenWebUI && await ready(webUI.url + '/ready')) {
        registerMachines();
        return openBrowser(webUI);
    }
    const config = reopenWebUI ? undefined : inventory();
    await startCad();
    await startWebUI();
    registerMachines();
    register('register-cad.py');
    if (reopenWebUI) return openBrowser(webUI);
    await preload(STATE, config);
    const results = await Promise.allSettled([openBrowser(webUI), openN8n()]);
    for (const result of results) {
        if (result.status === 'rejected') {
            console.error(result.reason.message);
            process.exitCode = 1;
        }
    }
}

if (require.main === module) main(process.argv[2]).catch(error => {
    console.error('Lab:', error.message, error.cause?.message ?? '');
    process.exitCode = 1;
});
module.exports = { seedCadProfiles, preload, pull };
