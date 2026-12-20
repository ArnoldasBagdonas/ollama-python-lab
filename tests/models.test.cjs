const { test } = require('node:test');
const assert = require('node:assert/strict');
const http = require('node:http');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { json } = require('node:stream/consumers');
const { inventory, api } = require('../.devcontainer/models.cjs');
const { createProxy } = require('../.devcontainer/ollama-proxy.cjs');
const { downloads, preload } = require('../.devcontainer/run.cjs');

test('inventory and download shortcuts preserve priority and skip installed models', () => {
    const config = inventory();
    const [first, second] = config.startup;
    const installed = new Set([first]);
    assert.deepEqual(downloads('', config, installed), []);
    assert.deepEqual(downloads('r, r, example, example:latest', config, installed), [second, 'example:latest']);
    assert.deepEqual(downloads('d,r', config, installed), config.defaults.filter(name => name !== first));
    assert.equal(config.defaults.includes(second), true);
});

async function listen(t, server) {
    await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
    t.after(() => server.close());
    return 'http://127.0.0.1:' + server.address().port;
}

test('make run publishes one successful model selection for OpenCode, Qwen, Pi and Goose', async t => {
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
    assert.deepEqual(profile('pi-mcp.json').mcpServers, {});
    assert.equal(switched.mcpServers, undefined);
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

    failCreate = true;
    await preload(directory);
    assert.equal(process.exitCode, 1);
    assert.deepEqual(errors.mock.calls.at(-1).arguments, ['Coding client configuration failed:', 'create failed']);
    assert.equal(settings().model, 'ollama/' + custom);
    assert.deepEqual(qwenSettings(), switched);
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
