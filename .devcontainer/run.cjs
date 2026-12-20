const fs = require('node:fs');
const net = require('node:net');
const path = require('node:path');
const { createHash, randomUUID } = require('node:crypto');
const { spawn, execFileSync } = require('node:child_process');
const readline = require('node:readline');
const { Readable } = require('node:stream');
const { setTimeout: sleep } = require('node:timers/promises');
const { STATE, VENV, OLLAMA, api, inventory, tag, cappedContext } = require('./models.cjs');

const url = 'http://127.0.0.1:3000';
const log = STATE + '/server.log';
const data = STATE + '/data';

async function ready() {
    try {
        const response = await fetch(url + '/ready', { signal: AbortSignal.timeout(2000) });
        await response.body?.cancel();
        return response.ok;
    } catch {
        return false;
    }
}

async function startWebUI() {
    execFileSync('mountpoint', ['-q', STATE]);
    const executable = VENV + '/bin/open-webui';
    if (!fs.existsSync(VENV + '/.installed') || !fs.existsSync(executable)) {
        throw Error('Rebuild the devcontainer to finish Open WebUI setup.');
    }
    await api('version');
    if (await ready()) return;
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
        if (await ready()) return;
        // Exit 75 means another launcher owns the lock and is starting WebUI.
        if (child.signalCode || (child.exitCode !== null && child.exitCode !== 75)) {
            throw Error('Open WebUI exited. See ' + log);
        }
        await sleep(1000);
    }
    throw Error('Open WebUI did not become ready. See ' + log);
}

function printInventory(config, installed, loaded) {
    const names = new Set();
    function row(name, marked) {
        names.add(name);
        const status = loaded.has(name) ? 'loaded' : installed.has(name) ? 'installed' : 'missing';
        console.log(' ', marked ? '*' : ' ', status.padEnd(9), name);
    }
    console.log('\nOpen WebUI inventory (* = category default)');
    for (const group of config.models) {
        console.log('\n' + group.name);
        if (group.description) console.log('  ' + group.description);
        for (const name of group.models) row(name, name === group.default);
    }
    console.log('\nRecommended models');
    for (const item of config.recommended) {
        row(tag(item.model), true);
        if (item.description) console.log('              ' + item.description);
    }
    const missing = [...names].filter(name => !installed.has(name)).length;
    console.log('\n%d models available, %d installed, %d missing.', names.size, names.size - missing, missing);
}

async function ask(prompt) {
    const input = readline.createInterface({ input: process.stdin, output: process.stdout });
    try {
        process.stdout.write(prompt);
        for await (const line of input) return line.trim();
        return '';
    } finally {
        input.close();
    }
}

function downloads(answer, config, installed) {
    const chosen = new Set();
    for (const token of answer.split(',').map(s => s.trim()).filter(Boolean)) {
        const names = /^r$/i.test(token) ? config.startup : /^d$/i.test(token) ? config.defaults : [tag(token)];
        for (const name of names) if (!installed.has(name)) chosen.add(name);
    }
    return [...chosen];
}

async function choose(config, installed, requested) {
    if (!process.stdin.isTTY) return [];
    if (requested) {
        if (installed.has(requested)) return [];
        const answer = await ask('Install ' + requested + '? Type y or press Enter to skip: ');
        return /^y(es)?$/i.test(answer) ? [requested] : [];
    }
    console.log('\nInstall models?\n');
    console.log('  r   Recommended models    (%d missing)', downloads('r', config, installed).length);
    console.log('  d   All defaults          (%d missing)', downloads('d', config, installed).length);
    console.log('\nEnter shortcuts or model names separated by commas, e.g. r, nemotron-3.5-lightning:30b');
    console.log('Press Enter to skip downloads.');
    return downloads(await ask('> '), config, installed);
}

async function pull(model) {
    console.log('Ollama: downloading', model);
    const response = await fetch(OLLAMA + '/api/pull', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ model, stream: true }),
    });
    const lines = readline.createInterface({ input: Readable.fromWeb(response.body) });
    let previous;
    for await (const line of lines) {
        if (!line.trim()) continue;
        const { status, error } = JSON.parse(line);
        if (error || !response.ok) throw Object.assign(Error(error || response.statusText), { status: response.status });
        if (status !== previous) console.log('Ollama:', status);
        previous = status;
    }
    if (previous !== 'success') throw Error('Incomplete download for ' + model);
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
    publishClientSettings(directory, openCode, qwen, piModels, goose);
    console.log('Run pi, opencode, qwen or goose session to use', model);
    if (!definition.capabilities.tools) console.log('For coding tasks, select a model with Ollama tool support.');
    // Qwen Code 0.29.10 pads its first prompt estimate by 20,000 tokens.
    if (context && context <= 20000) {
        console.warn('Qwen Code may return an empty first reply at this context. Use a tool-capable model with at least 32768 context tokens.');
    }
}

async function preload(directory = STATE) {
    const config = inventory();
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
    try {
        await api('generate', { model, prompt: '', stream: false, keep_alive: '30m' });
    } catch (error) {
        console.error('Ollama: could not preload', model, error.message);
        console.error('If memory is insufficient, lower the context in models.json or choose another model in WebUI.');
        process.exitCode = 1;
        return;
    }
    const active = (await api('ps')).models.find(m => (m.name || m.model) === model);
    console.log('Ollama: %s is ready. Context: %s', model, active?.context_length ?? 'unknown');
    const configured = config.context.get(model.toLowerCase());
    const limit = configured && cappedContext(configured, info.model_info);
    try {
        await configureCodingClients(directory, { model, capabilities: info.capabilities, limit, activeContext: active?.context_length });
    } catch (error) {
        console.error('Coding client configuration failed:', error.message);
        process.exitCode = 1;
    }
}

async function openBrowser() {
    if (!process.env.VSCODE_IPC_HOOK_CLI) return console.log('Open WebUI:', url);
    const deadline = Date.now() + 20000;
    while (Date.now() < deadline) {
        const socket = net.connect('\0ollama-lab-webui-' + process.getuid());
        socket.setTimeout(30000, () => socket.destroy(Error('VS Code browser timed out.')));
        try {
            for await (const line of readline.createInterface({ input: socket })) {
                const message = JSON.parse(line);
                if (message.error) throw Error(message.error);
                if (message.url) console.log('Open WebUI:', message.url);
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
    throw Error('Reload the VS Code window to activate its browser bridge, then run make run again.');
}

async function main() {
    await startWebUI();
    if (process.env.LAB_SANDBOX_KEY) {
        execFileSync('flock', [STATE + '/install.lock', VENV + '/bin/python',
            path.join(__dirname, 'register-sandbox.py')], {
            stdio: 'inherit', cwd: data, env: { ...process.env, DATA_DIR: data },
        });
    }
    await preload();
    await openBrowser();
}

if (require.main === module) main().catch(error => {
    console.error('Open WebUI:', error.message, error.cause?.message ?? '');
    process.exitCode = 1;
});
module.exports = { downloads, preload };
