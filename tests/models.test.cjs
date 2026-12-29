const { test } = require('node:test');
const assert = require('node:assert/strict');
const http = require('node:http');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { json } = require('node:stream/consumers');
const { inventory, npuInventory, api } = require('../.devcontainer/models.cjs');
const { createProxy } = require('../.devcontainer/ollama-proxy.cjs');
const { createSandboxNpu } = require('../.devcontainer/sandbox-npu.cjs');
const { downloads } = require('../.devcontainer/model-menu.cjs');
const { preload, pull } = require('../.devcontainer/run.cjs');
const { runNpu, selectInstalled, download } = require('../.devcontainer/npu.cjs');

test('inventory and download shortcuts preserve priority and skip installed models', () => {
    const config = inventory();
    const [first, second] = config.startup;
    const installed = new Set([first]);
    assert.deepEqual(downloads('', config, installed), []);
    assert.deepEqual(downloads('r, r, example, example:latest', config, installed), [second, 'example:latest']);
    assert.deepEqual(downloads('d,r', config, installed), config.defaults.filter(name => name !== first));
    assert.equal(config.defaults.includes(second), true);
});

test('GPU model presets separate context capacity from execution deadlines', t => {
    const file = path.resolve(__dirname, '../model-config/models.gpu.json');
    const config = {
        recommended: [{ model: 'example' }],
        models: [{ name: 'Examples', default: 'example', models: ['example', 'slow'] }],
        execution_defaults: { request_timeout_seconds: 240, run_timeout_seconds: 1200 },
        model_settings: {
            'example:latest': { context: 4096, max_context: 8192 },
            'slow:latest': { context: null, max_context: 32768, request_timeout_seconds: 700 },
        },
    };
    const readFile = fs.readFileSync;
    t.mock.method(fs, 'readFileSync', (name, ...args) =>
        name === file ? JSON.stringify(config) : readFile(name, ...args));
    const loaded = inventory();
    assert.equal(loaded.context.get('example:latest'), 4096);
    assert.equal(loaded.max_context['example:latest'], 8192);
    assert.equal(loaded.context.has('slow:latest'), false);
    assert.equal(loaded.execution.get('slow:latest').request_timeout_seconds, 700);
    assert.equal(loaded.execution.get('slow:latest').run_timeout_seconds, 1200);
    config.model_settings['slow:latest'].run_timeout_seconds = 0;
    assert.throws(inventory, /slow:latest run_timeout_seconds/);
});

test('preload validates configured context maximums before contacting Ollama', async t => {
    const file = path.resolve(__dirname, '../model-config/models.gpu.json');
    const config = {
        recommended: [{ model: 'example' }],
        models: [{ name: 'Examples', default: 'example', models: ['example'] }],
        context: { EXAMPLE: 8193 },
        max_context: { 'example:latest': 8192 },
    };
    const readFile = fs.readFileSync;
    t.mock.method(fs, 'readFileSync', (name, ...args) =>
        name === file ? JSON.stringify(config) : readFile(name, ...args));
    const fetch = t.mock.method(global, 'fetch', () => assert.fail('Unexpected Ollama request'));

    await assert.rejects(preload(), /example:latest \(8193\) exceeds max_context \(8192\)/);
    config.context.EXAMPLE = 8192;
    assert.equal(inventory().context.get('example:latest'), 8192);
    config.context.EXAMPLE = null;
    assert.equal(inventory().context.has('example:latest'), false);
    config.max_context['example:latest'] = null;
    await assert.rejects(preload(), /max_context for example:latest must be a positive integer/);
    delete config.max_context['example:latest'];
    await assert.rejects(preload(), /missing max_context for example:latest/);
    assert.equal(fetch.mock.callCount(), 0);
});

async function listen(t, server) {
    await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
    t.after(() => server.close());
    return 'http://127.0.0.1:' + server.address().port;
}

test('Sandbox discovery preserves the terminal tools and adds scoped NPU operations', async t => {
    const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'sandbox-npu-test-'));
    t.after(() => fs.rmSync(directory, { recursive: true, force: true }));
    const keyFile = path.join(directory, 'key');
    fs.writeFileSync(keyFile, 'test-key');
    const auth = { Authorization: 'Bearer test-key', 'Content-Type': 'application/json' };
    const terminal = await listen(t, http.createServer((request, response) => {
        assert.equal(request.url, '/terminal-openapi.json');
        assert.equal(request.headers.authorization, auth.Authorization);
        response.end(JSON.stringify({ paths: { '/execute': { post: { operationId: 'run_command' } } } }));
    }));
    const cad = await listen(t, http.createServer(async (request, response) => {
        assert.equal(request.url, '/sandbox/npu/inspect-reference');
        assert.deepEqual(await json(request), { image: '/sandbox/drawing.png', question: 'Identify features' });
        response.end(JSON.stringify({ observations: 'A visible hole' }));
    }));
    const base = await listen(t, createSandboxNpu({ keyFile, terminal, cad }));
    assert.equal((await fetch(base + '/openapi.json')).status, 401);
    const specification = await (await fetch(base + '/openapi.json', { headers: auth })).json();
    assert.equal(specification.paths['/execute'].post.operationId, 'run_command');
    assert.equal(specification.paths['/npu/models'].get.operationId, 'npu_models');
    assert.equal((await fetch(base + '/npu/install', { headers: auth })).status, 404);
    const response = await fetch(base + '/npu/inspect-reference', {
        method: 'POST', headers: auth, body: JSON.stringify({ image: '/sandbox/drawing.png', question: 'Identify features' }),
    });
    assert.deepEqual(await response.json(), { observations: 'A visible hole' });
});

test('make run publishes one successful model selection for the clients and n8n', async t => {
    const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'coding-clients-'));
    t.after(() => fs.rmSync(directory, { recursive: true, force: true }));
    t.mock.method(console, 'log', () => {});
    const warnings = t.mock.method(console, 'warn', () => {});
    const file = path.join(directory, 'opencode', 'opencode.json');
    fs.mkdirSync(path.dirname(file));
    fs.writeFileSync(file, '{"model":"previous"}');
    const settings = () => JSON.parse(fs.readFileSync(file, 'utf8'));
    const profile = file => JSON.parse(fs.readFileSync(path.join(directory, 'client-profiles', 'selected', file), 'utf8'));
    const qwenSettings = () => profile('qwen.json');
    const model = inventory().startup[0];
    const custom = 'example/custom:latest';
    const requested = process.env.WEBUI_MODEL;
    const browser = process.env.AGENT_BROWSER;
    const previousExitCode = process.exitCode;
    t.after(() => {
        process.exitCode = previousExitCode;
        if (requested === undefined) delete process.env.WEBUI_MODEL;
        else process.env.WEBUI_MODEL = requested;
        if (browser === undefined) delete process.env.AGENT_BROWSER;
        else process.env.AGENT_BROWSER = browser;
    });
    const created = [];
    const copied = [];
    const starter = require('../.devcontainer/n8n/workflow.json');
    const n8nModel = starter.nodes.find(node => node.name === 'Ollama Chat Model').parameters.model;
    let active;
    let failCreate = false;
    t.mock.method(global, 'fetch', async (url, options) => {
        const body = options && JSON.parse(options.body);
        assert.equal(new URL(url).origin, 'http://ollama:11434');
        switch (new URL(url).pathname) {
        case '/api/tags': return Response.json({ models: [model, custom].map(name => ({ name })) });
        case '/api/ps': return Response.json({ models: active ? [{ name: active, context_length: 8192 }] : [] });
        case '/api/show':
            return Response.json({
                capabilities: body.model === model ? ['completion', 'tools', 'vision'] : ['completion'],
                model_info: { context_length: 8192 },
            });
        case '/api/generate': active = body.model; return Response.json({ done: true });
        case '/api/create':
            created.push(body);
            return failCreate ? Response.json({ error: 'create failed' }, { status: 500 }) : Response.json({ status: 'success' });
        case '/api/copy':
            copied.push(body);
            return new Response(null);
        default: assert.fail(url);
        }
    });
    process.env.WEBUI_MODEL = model;
    process.env.AGENT_BROWSER = '1';
    await preload(directory);
    const provider = settings().providers.ollama;
    assert.equal(settings().model, 'ollama/' + model);
    assert.equal(provider.settings.baseURL, 'http://ollama:11434/v1');
    assert.equal(provider.models[model].limit.context, 8192);
    assert.deepEqual(provider.models[model].capabilities, { tools: true, input: ['text', 'image'] });
    assert.match(provider.models[model].modelID, /^ollama-lab-opencode:/);
    assert.deepEqual(created, [{ model: provider.models[model].modelID, from: model, parameters: { num_ctx: 8192 }, stream: false }]);
    assert.deepEqual(copied, [{ source: provider.models[model].modelID, destination: n8nModel }]);
    const qwen = qwenSettings();
    const pi = profile('pi-models.json').providers.ollama;
    assert.equal(pi.baseUrl, 'http://ollama:11434/v1');
    assert.deepEqual(pi.models, [{ id: qwen.model.name, name: model, input: ['text', 'image'], contextWindow: 8192, maxTokens: 4096 }]);
    assert.deepEqual(profile('pi-mcp.json').mcpServers, qwen.mcpServers);
    const goose = profile('goose.yaml');
    assert.equal(goose.active_provider, 'ollama');
    assert.equal(goose.OLLAMA_HOST, 'http://ollama:11434');
    assert.equal(goose.providers.ollama.model, qwen.model.name);
    assert.equal(goose.GOOSE_INPUT_LIMIT, 8192);
    assert.equal(goose.extensions.developer.enabled, true);
    assert.equal(qwen.security.auth.selectedType, 'openai');
    assert.equal(qwen.mcpServers.playwright.command, 'playwright-mcp');
    assert.ok(qwen.mcpServers.playwright.args.includes('--headless'));
    assert.equal(qwen.model.name, provider.models[model].modelID);
    const [local] = qwen.modelProviders.openai;
    assert.equal(local.id, qwen.model.name);
    assert.equal(local.name, model);
    assert.equal(local.baseUrl, provider.settings.baseURL);
    assert.equal(qwen.env[local.envKey], 'ollama');
    assert.deepEqual(local.generationConfig, { contextWindowSize: 8192, modalities: { image: true } });
    assert.match(warnings.mock.calls[0].arguments[0], /Qwen Code.*32768/);

    process.env.WEBUI_MODEL = 'example/custom';
    delete process.env.AGENT_BROWSER;
    await preload(directory);
    assert.equal(created.length, 1);
    assert.deepEqual(copied.at(-1), { source: custom, destination: n8nModel });
    assert.equal(settings().model, 'ollama/' + custom);
    assert.deepEqual(settings().providers.ollama.models[custom], {
        limit: { context: 8192 }, capabilities: { tools: false, input: ['text'] },
    });
    const switched = qwenSettings();
    const switchedPi = profile('pi-models.json');
    const switchedGoose = profile('goose.yaml');
    assert.equal(switchedGoose.providers.ollama.model, custom);
    assert.deepEqual(switchedPi.providers.ollama.models[0].input, ['text']);
    assert.equal(switchedPi.providers.ollama.models[0].id, custom);
    assert.deepEqual(Object.keys(profile('pi-mcp.json').mcpServers), ['lab-cad']);
    assert.equal(switched.mcpServers['lab-cad'].command, '/usr/local/bin/python');
    assert.equal(settings().mcp.servers['lab-cad'].type, 'local');
    assert.equal(switchedGoose.extensions['lab-cad'].type, 'stdio');
    assert.equal(switched.model.name, custom);
    assert.equal(switched.modelProviders.openai[0].id, custom);
    assert.deepEqual(switched.modelProviders.openai[0].generationConfig, { contextWindowSize: 8192, modalities: { image: false } });

    process.env.WEBUI_MODEL = model;
    const errors = t.mock.method(console, 'error', () => {});
    const write = fs.writeFileSync;
    const failWrite = t.mock.method(fs, 'writeFileSync', (file, ...args) => {
        if (path.basename(file).startsWith('qwen.json.')) throw Error('disk full');
        return write(file, ...args);
    });
    await preload(directory);
    failWrite.mock.restore();
    assert.deepEqual(errors.mock.calls.at(-1).arguments, ['Coding client configuration failed:', 'disk full']);
    assert.equal(settings().model, 'ollama/' + custom);
    assert.deepEqual(qwenSettings(), switched);
    assert.deepEqual(profile('pi-models.json'), switchedPi);
    assert.deepEqual(profile('goose.yaml'), switchedGoose);
    assert.equal(copied.length, 2);

    failCreate = true;
    await preload(directory);
    assert.equal(process.exitCode, 1);
    assert.deepEqual(errors.mock.calls.at(-1).arguments, ['Coding client configuration failed:', 'create failed']);
    assert.equal(settings().model, 'ollama/' + custom);
    assert.deepEqual(qwenSettings(), switched);
    assert.equal(copied.length, 2);
});

test('proxy caps context, reloads settings and streams chats without changing other options', async t => {
    const upstream = await listen(t, http.createServer(async (req, res) => {
        if (req.url === '/api/version') return res.end('{"version":"test"}');
        const input = await json(req);
        if (req.url === '/api/show') {
            if (input.model === 'absent') {
                res.writeHead(404);
                return res.end('{"error":"missing model"}');
            }
            return res.end(JSON.stringify({ model_info: {
                'general.architecture': 'demo', 'demo.context_length': 65536,
                'clip.vision.context_length': 512,
            } }));
        }
        if (input.stream) {
            res.write(JSON.stringify(input) + '\n');
            return setTimeout(() => res.end('{"done":true}\n'), 10);
        }
        res.end(JSON.stringify(input));
    }));
    const context = new Map([['demo:latest', 100000], ['absent:latest', 100]]);
    const proxy = await listen(t, createProxy(upstream, () => ({ context })));
    assert.equal((await api('version', undefined, proxy)).version, 'test');
    const body = { model: 'demo', options: { num_ctx: 123, temperature: 0.2 } };
    const generated = await api('generate', body, proxy);
    assert.deepEqual(generated.options, { num_ctx: 65536, temperature: 0.2 });
    context.set('demo:latest', 8192);
    const response = await fetch(proxy + '/api/chat', {
        method: 'POST', body: JSON.stringify({ ...body, stream: true }),
    });
    const chunks = (await response.text()).trim().split('\n').map(JSON.parse);
    assert.equal(chunks[0].options.num_ctx, 8192);
    assert.equal(chunks[1].done, true);
    assert.deepEqual((await api('chat', { ...body, model: 'other' }, proxy)).options, { temperature: 0.2 });
    assert.deepEqual(await api('pull', body, proxy), body);
    await assert.rejects(api('generate', { model: 'absent' }, proxy), { status: 404 });
});

test('NPU startup follows installed recommendations and explicit selection has no fallback', () => {
    const config = npuInventory();
    const [normal, fallback] = config.startup;
    const speech = 'parakeet-tdt-v3:0.6b';
    assert.equal(normal, 'qwen3.5:9b');
    assert.equal(fallback, 'qwen3.5:4b');
    assert.equal(config.byTag.get(normal).id, 'qwen3.5-9b-FLM');
    assert.equal(config.byTag.get(normal).context, 16384);
    assert.equal(config.byTag.get(normal).max_context, 262144);
    assert.equal(config.byTag.get(speech).context, null);
    assert.equal(config.byTag.get(speech).max_context, null);
    assert.equal(selectInstalled(config, new Set([fallback, normal, speech])), normal);
    assert.equal(selectInstalled(config, new Set([fallback])), fallback);
    assert.equal(selectInstalled(config, new Set([speech])), undefined);
    assert.equal(selectInstalled(config, new Set([normal]), fallback), undefined);
    assert.equal(selectInstalled(config, new Set([normal, speech]), speech), speech);
    const available = new Set([normal, fallback, speech]);
    assert.deepEqual(downloads('r, d, ' + speech, config, new Set([fallback]), { available }), [normal, speech]);
});

test('NPU catalog rejects contexts above the maximum and token settings on speech recognition', t => {
    const config = structuredClone(require('../model-config/models.npu.json'));
    const file = path.resolve(__dirname, '../model-config/models.npu.json');
    const readFile = fs.readFileSync;
    t.mock.method(fs, 'readFileSync', (name, ...args) =>
        name === file ? JSON.stringify(config) : readFile(name, ...args));
    const name = config.recommended[0].model;
    config.context[name] = config.max_context[name] + 1;
    assert.throws(() => npuInventory(), /exceeds max_context/);
    config.context[name] = 16384;
    config.context['parakeet-tdt-v3:0.6b'] = 8192;
    assert.throws(() => npuInventory(), /without a token maximum/);
    config.context['parakeet-tdt-v3:0.6b'] = null;
    config.recommended.unshift({ model: 'parakeet-tdt-v3:0.6b', description: 'Transcription' });
    assert.throws(() => npuInventory(), /recommendations must be listed models with token context/);
});

test('make npu applies the CAD startup context and loads explicit speech without it', async t => {
    const config = npuInventory();
    const [normal, fallback] = config.startup.map(name => config.byTag.get(name));
    const speech = 'parakeet-tdt-v3-0.6b-FLM';
    const calls = [];
    t.mock.method(console, 'log', () => {});
    t.mock.method(global, 'fetch', async (url, options) => {
        const endpoint = new URL(url).pathname;
        if (endpoint === '/v1/models') {
            return Response.json({ data: [normal.id, fallback.id, speech].map(id => ({ id })) });
        }
        if (endpoint === '/v1/health') return Response.json({});
        calls.push({ endpoint, body: JSON.parse(options.body) });
        return Response.json({});
    });
    const base = process.env.LAB_NPU_URL;
    const model = process.env.WEBUI_MODEL;
    t.after(() => {
        if (base === undefined) delete process.env.LAB_NPU_URL;
        else process.env.LAB_NPU_URL = base;
        if (model === undefined) delete process.env.WEBUI_MODEL;
        else process.env.WEBUI_MODEL = model;
    });
    process.env.LAB_NPU_URL = 'http://lemonade:13305/v1';
    delete process.env.WEBUI_MODEL;
    await runNpu();
    assert.deepEqual(calls.splice(0), [
        { endpoint: '/v1/models/' + normal.id + '/options', body: { ctx_size: 16384 } },
        { endpoint: '/v1/models/' + fallback.id + '/options', body: { ctx_size: 8192 } },
        { endpoint: '/v1/load', body: { model_name: normal.id, ctx_size: 16384, save_options: true } },
    ]);
    process.env.WEBUI_MODEL = 'parakeet-tdt-v3:0.6b';
    await runNpu();
    assert.deepEqual(calls.at(-1), { endpoint: '/v1/load', body: { model_name: speech } });
});

test('Ollama prints layer progress even when its status stays the same', async t => {
    const log = t.mock.method(console, 'log', () => {});
    let now = 0;
    t.mock.method(Date, 'now', () => now += 1000);
    t.mock.method(global, 'fetch', async () => new Response([
        { status: 'pulling layer', total: 4194304, completed: 0 },
        { status: 'pulling layer', total: 4194304, completed: 2097152 },
        { status: 'pulling layer', total: 4194304, completed: 4194304 },
        { status: 'pulling metadata', total: 128, completed: 128 },
        { status: 'success' },
    ].map(event => JSON.stringify(event)).join('\n')));

    await pull('example:latest');
    assert.deepEqual(log.mock.calls.slice(1).map(call => call.arguments[1]), [
        'pulling layer  0% (0.0 / 4.0 MiB)', 'pulling layer  50% (2.0 / 4.0 MiB)',
        'pulling layer  100% (4.0 / 4.0 MiB)', 'pulling metadata  100% (128 / 128 B)', 'success',
    ]);
});

for (const native of [true, false]) test('Lemonade reports ' + (native ? 'native FastFlowLM logs' : 'job progress without native logs'), async t => {
    const model = 'qwen3.5-9b-FLM';
    const id = 'model:' + model;
    const logger = t.mock.method(console, 'log', () => {});
    let socket;
    class LogSocket extends EventTarget {
        static OPEN = 1;
        constructor(url) {
            super();
            assert.equal(url.href, 'ws://lemonade:13305/logs/stream');
            socket = this;
            queueMicrotask(() => {
                this.readyState = native ? LogSocket.OPEN : 3;
                this.dispatchEvent(new Event(native ? 'open' : 'error'));
            });
        }
        send(message) {
            assert.equal(JSON.parse(message).type, 'logs.subscribe');
            this.message({ type: 'logs.snapshot', entries: [{ tag: 'FLM', line: '[FLM]  Downloading: 91%' }] });
        }
        message(message) {
            this.dispatchEvent(new MessageEvent('message', { data: JSON.stringify(message) }));
        }
        close() { this.readyState = 3; }
    }
    const descriptor = Object.getOwnPropertyDescriptor(global, 'WebSocket');
    Object.defineProperty(global, 'WebSocket', { configurable: true, value: LogSocket });
    t.after(() => Object.defineProperty(global, 'WebSocket', descriptor));
    const fetch = t.mock.method(global, 'fetch', async (url, options) => {
        switch (new URL(url).pathname) {
            case '/v1/pull':
                assert.deepEqual(JSON.parse(options.body), {
                    model_name: model, do_not_upgrade: true, stream: true, subscribe: false,
                });
                if (native) {
                    for (const [tag, line] of [
                        ['FLM', '[FLM]  Model: qwen3.5:4b'],
                        ['FLM', '[FLM]  Downloading: 87%'],
                        ['FLM', '[FLM]  Model: qwen3.5:9b'],
                        ['Router', '[FLM]  Downloading: 64%'],
                        ['FLM', '2026-12-26 21:50:00.000 [Info] (FLM) \u001b[K[FLM]  Downloading: 42.0% (42.0MB / 100.0MB)'],
                    ]) socket.message({ type: 'logs.entry', entry: { tag, line } });
                }
                return Response.json({ id, status: 'downloading', file: 'model.q4nx',
                    file_index: 4, total_files: 6, percent: 42 });
            case '/v1/downloads':
                return Response.json([{ id, status: 'completed', complete: true }]);
            default:
                assert.fail('Unexpected Lemonade request: ' + url);
        }
    });
    await download('http://lemonade:13305/v1', '/pull',
        { model_name: model, do_not_upgrade: true }, 'qwen3.5:9b');
    assert.equal(fetch.mock.callCount(), 2);
    assert.deepEqual(logger.mock.calls.map(call => call.arguments[0]), [
        native ? '[FLM]  Downloading: 42.0% (42.0MB / 100.0MB)' : 'Lemonade: qwen3.5:9b  model.q4nx (4/6) 42%',
        'Lemonade: qwen3.5:9b download complete.',
    ]);
    assert.equal(socket.readyState, 3);
});
