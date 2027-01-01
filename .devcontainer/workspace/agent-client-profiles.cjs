// Configures Cline and publishes model settings for OpenCode, Qwen Code, Pi, and Goose.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { createHash, randomUUID } = require('node:crypto');
const { OLLAMA, api, inventory, tag, cappedContext } = require('./ollama-models.cjs');

async function configureCline() {
    const directory = os.homedir() + '/.cline/data';
    const state = directory + '/globalState.json';
    if (fs.existsSync(state) || fs.existsSync(directory + '/settings/providers.json')) {
        console.log('Keeping existing Cline settings.');
        return;
    }
    const { startup, context } = inventory();
    const model = startup[0];
    let limit = context.get(model.toLowerCase());
    if (limit) {
        try {
            const show = await api('show', { model });
            limit = cappedContext(limit, show.model_info);
        } catch {
            console.log('Cannot inspect the recommended model yet. Using models.ollama.json for Cline setup.');
        }
    }
    const settings = {
        welcomeViewCompleted: true, ollamaBaseUrl: OLLAMA,
        ollamaApiOptionsCtxNum: limit ? String(limit) : undefined,
        planModeApiProvider: 'ollama', planModeOllamaModelId: model,
        actModeApiProvider: 'ollama', actModeOllamaModelId: model,
    };
    fs.mkdirSync(directory, { recursive: true });
    fs.writeFileSync(state, JSON.stringify(settings, null, 2), { flag: 'wx' });
    console.log('Cline Plan and Act use', model, 'at', OLLAMA);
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

function initializeProfiles(directory) {
    const selected = path.join(directory, 'client-profiles', 'selected');
    const read = filename => {
        const file = path.join(selected, filename);
        return fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, 'utf8')) : {};
    };
    const openCode = read('opencode.json');
    const qwen = read('qwen.json');
    const goose = read('goose.yaml');
    const previousServer = '/opt/ollama-lab/.devcontainer/cad/server.py';
    const savedEntries = [openCode.mcp, openCode.mcp?.servers, qwen.mcpServers, goose.extensions];
    for (const entries of savedEntries) {
        const tool = entries?.['lab-cad'];
        if (tool?.args?.includes(previousServer) || Array.isArray(tool?.command) && tool.command.includes(previousServer)) {
            delete entries['lab-cad'];
        }
    }
    const home = os.homedir();
    const clineFiles = new Set([
        process.env.CLINE_MCP_SETTINGS_PATH || path.join(home, '.cline/data/settings/cline_mcp_settings.json'),
        path.join(process.env.VSCODE_AGENT_FOLDER || path.join(home, '.vscode-server'),
            'data/User/globalStorage/saoudrizwan.claude-dev/settings/cline_mcp_settings.json'),
    ]);
    for (const file of clineFiles) {
        if (!fs.existsSync(file)) continue;
        const settings = JSON.parse(fs.readFileSync(file, 'utf8'));
        if (!settings.mcpServers?.['lab-cad']?.args?.includes(previousServer)) continue;
        delete settings.mcpServers['lab-cad'];
        replaceFile(file, temporary => {
            fs.writeFileSync(temporary, JSON.stringify(settings, null, 2) + '\n', { mode: 0o600, flag: 'wx' });
        });
    }
    publishClientSettings(directory, openCode, qwen, read('pi-models.json'), goose);
}

function configureCodingClients(directory, { model, capabilities, context }) {
    const vision = capabilities.includes('vision');
    const definition = {
        capabilities: {
            tools: capabilities.includes('tools'),
            input: vision ? ['text', 'image'] : ['text'],
        },
    };
    if (context) definition.limit = { context };
    const baseURL = OLLAMA + '/v1';
    const openCode = {
        model: 'ollama/' + model,
        providers: { ollama: { settings: { baseURL }, models: { [model]: definition } } },
        plugins: [path.join(__dirname, 'opencode-web-search')],
        websearch: { provider: 'lab-ddgs' },
    };
    const provider = {
        id: model, name: model, baseUrl: baseURL, envKey: 'OLLAMA_LAB_QWEN_KEY',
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

async function selectCodingModel(directory, config = inventory(), { requested = process.env.LAB_MODEL?.trim(), installed } = {}) {
    installed ??= new Set((await api('tags')).models.map(model => tag(model.model || model.name)));
    const model = requested ? tag(requested) : config.startup.find(name => installed.has(name));
    if (!model || !installed.has(model)) {
        console.log(model ? `Ollama: ${model} is not installed.` : 'Ollama: no recommended model is installed.');
        if (requested) process.exitCode = 1;
        return;
    }
    const info = await api('show', { model });
    if (!info.capabilities?.includes('completion')) throw Error(model + ' is not a chat model.');
    const configured = config.context.get(model.toLowerCase());
    const context = configured && cappedContext(configured, info.model_info);
    const savedContext = info.parameters?.match(/^num_ctx[ \t]+(\S+)/m)?.[1];
    const restoreDefault = context === null && savedContext !== undefined && savedContext !== '<nil>';
    try {
        if (restoreDefault || (context && Number(savedContext) !== context)) {
            // Apply the hardware setting in place so native and OpenAI-compatible clients use one tag.
            await api('create', { model, from: model, parameters: { num_ctx: context }, stream: false });
        }
        configureCodingClients(directory, { model, capabilities: info.capabilities, context });
        const sourceId = createHash('sha256').update(model).digest('hex').slice(0, 24);
        const oldProfile = 'ollama-lab-opencode:' + sourceId;
        if (installed.has(oldProfile)) {
            await api('delete', { model: oldProfile });
            console.log('Removed the old context tag:', oldProfile);
        }
    } catch (error) {
        console.error('Coding client configuration failed:', error.message);
        process.exitCode = 1;
    }
}

module.exports = { configureCline, initializeProfiles, selectCodingModel };

