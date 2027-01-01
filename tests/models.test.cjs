const { test } = require('node:test');
const assert = require('node:assert/strict');
const http = require('node:http');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { createHash } = require('node:crypto');
const { json } = require('node:stream/consumers');
const { inventory, api, showModelCatalog } = require('../.devcontainer/workspace/ollama-models.cjs');
const { createProxy } = require('../.devcontainer/workspace/local-services.cjs');
const { selectCodingModel, initializeProfiles } = require('../.devcontainer/workspace/agent-client-profiles.cjs');

test('model catalog reports each tag once and suggests installing a missing recommendation', async t => {
    const log = t.mock.method(console, 'log', () => {});
    const fetch = t.mock.method(global, 'fetch', async url => {
        assert.ok(url.endsWith('/api/tags') || url.endsWith('/api/ps'));
        return Response.json({ models: [{ name: 'ready:latest' }] });
    });
    const config = {
        startup: ['missing:latest'],
        models: [{ models: ['missing:latest', 'ready:latest'] }, { models: ['missing:latest'] }],
    };
    const installed = await showModelCatalog(config, '');
    const text = log.mock.calls.map(call => call.arguments.join(' ')).join('\n');
    assert.match(text, /Installed Ollama models: ready:latest/);
    assert.match(text, /installed \(loaded\)\s+ready:latest/);
    assert.equal((text.match(/n\.a\.\s+missing:latest/g) || []).length, 1);
    assert.match(text, /make ollama ACTION=install MODEL=missing:latest/);
    assert.deepEqual([...installed], ['ready:latest']);
    assert.equal(fetch.mock.callCount(), 2);
});

test('model selection validates configured context maximums before contacting Ollama', async t => {
    const file = path.resolve(__dirname, '../model-config/models.ollama.json');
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

    await assert.rejects(selectCodingModel(), /example:latest \(8193\) exceeds max_context \(8192\)/);
    config.context.EXAMPLE = 8192;
    assert.equal(inventory().context.get('example:latest'), 8192);
    config.context.EXAMPLE = null;
    assert.equal(inventory().context.get('example:latest'), null);
    config.max_context['example:latest'] = null;
    await assert.rejects(selectCodingModel(), /max_context for example:latest must be a positive integer/);
    delete config.max_context['example:latest'];
    await assert.rejects(selectCodingModel(), /missing max_context for example:latest/);
    assert.equal(fetch.mock.callCount(), 0);
});

test('profile migration removes only the retired lab CAD tools', t => {
    const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'coding-client-migration-'));
    const oldCline = process.env.CLINE_MCP_SETTINGS_PATH;
    const oldAgent = process.env.VSCODE_AGENT_FOLDER;
    t.after(() => {
        if (oldCline === undefined) delete process.env.CLINE_MCP_SETTINGS_PATH;
        else process.env.CLINE_MCP_SETTINGS_PATH = oldCline;
        if (oldAgent === undefined) delete process.env.VSCODE_AGENT_FOLDER;
        else process.env.VSCODE_AGENT_FOLDER = oldAgent;
        fs.rmSync(directory, { force: true, recursive: true });
    });
    const saved = path.join(directory, 'client-profiles', 'previous');
    fs.mkdirSync(saved, { recursive: true });
    fs.symlinkSync('previous', path.join(saved, '../selected'));
    process.env.CLINE_MCP_SETTINGS_PATH = path.join(directory, 'cline.json');
    process.env.VSCODE_AGENT_FOLDER = directory;
    const other = { command: 'my-tool' };
    const stale = { command: 'python', args: ['/opt/ollama-lab/.devcontainer/cad/server.py'] };
    const settings = { mcpServers: { 'lab-cad': stale, other } };
    fs.writeFileSync(process.env.CLINE_MCP_SETTINGS_PATH, JSON.stringify(settings));
    fs.writeFileSync(path.join(saved, 'qwen.json'), JSON.stringify(settings));

    initializeProfiles(directory);
    initializeProfiles(directory);
    const read = file => JSON.parse(fs.readFileSync(file, 'utf8'));
    assert.deepEqual(read(process.env.CLINE_MCP_SETTINGS_PATH).mcpServers, { other });
    assert.deepEqual(read(path.join(saved, '../selected/pi-mcp.json')).mcpServers, { other });
    assert.deepEqual(read(path.join(saved, 'qwen.json')), settings);
});

async function listen(t, server) {
    await new Promise((resolve, reject) => {
        server.once('error', reject);
        server.listen(0, '127.0.0.1', resolve);
    });
    t.after(() => server.close());
    return 'http://127.0.0.1:' + server.address().port;
}

test('Ollama selects coding client profiles without loading model weights', async t => {
    const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'coding-clients-'));
    t.after(() => fs.rmSync(directory, { recursive: true, force: true }));
    t.mock.method(console, 'log', () => {});
    t.mock.method(console, 'warn', () => {});
    const file = path.join(directory, 'opencode', 'opencode.json');
    fs.mkdirSync(path.dirname(file));
    fs.writeFileSync(file, '{"model":"previous"}');
    const settings = () => JSON.parse(fs.readFileSync(file, 'utf8'));
    const profile = file => JSON.parse(fs.readFileSync(path.join(directory, 'client-profiles', 'selected', file), 'utf8'));
    const qwenSettings = () => profile('qwen.json');
    const model = inventory().startup[0];
    const custom = 'example/custom:latest';
    const oldProfile = 'ollama-lab-opencode:' + createHash('sha256').update(model).digest('hex').slice(0, 24);
    const installed = new Set([model, custom, oldProfile]);
    const requested = process.env.LAB_MODEL;
    const browser = process.env.AGENT_BROWSER;
    const previousExitCode = process.exitCode;
    t.after(() => {
        process.exitCode = previousExitCode;
        if (requested === undefined) delete process.env.LAB_MODEL;
        else process.env.LAB_MODEL = requested;
        if (browser === undefined) delete process.env.AGENT_BROWSER;
        else process.env.AGENT_BROWSER = browser;
    });
    const created = [];
    let savedContext;
    let failCreate = false;
    t.mock.method(global, 'fetch', async (url, options) => {
        const body = options && JSON.parse(options.body);
        assert.equal(new URL(url).origin, 'http://ollama:11434');
        switch (new URL(url).pathname) {
        case '/api/tags': return Response.json({ models: [...installed].map(name => ({ name })) });
        case '/api/show':
            return Response.json({
                capabilities: body.model === model ? ['completion', 'tools', 'vision'] : ['completion'],
                model_info: { context_length: 8192 },
                parameters: savedContext === undefined ? '' : `num_ctx ${savedContext ?? '<nil>'}`,
            });
        case '/api/create':
            created.push(body);
            if (failCreate) return Response.json({ error: 'create failed' }, { status: 500 });
            savedContext = body.parameters.num_ctx;
            return Response.json({ status: 'success' });
        case '/api/delete':
            assert.equal(options.method, 'DELETE');
            assert.equal(body.model, oldProfile);
            installed.delete(body.model);
            return new Response();
        default: assert.fail(url);
        }
    });
    process.env.LAB_MODEL = model;
    process.env.AGENT_BROWSER = '1';
    await selectCodingModel(directory);
    const provider = settings().providers.ollama;
    assert.equal(settings().model, 'ollama/' + model);
    assert.equal(provider.settings.baseURL, 'http://ollama:11434/v1');
    assert.equal(provider.models[model].limit.context, 8192);
    assert.deepEqual(provider.models[model].capabilities, { tools: true, input: ['text', 'image'] });
    assert.equal(provider.models[model].modelID, undefined);
    assert.deepEqual(created, [{ model, from: model, parameters: { num_ctx: 8192 }, stream: false }]);
    assert.deepEqual([...installed], [model, custom]);
    const qwen = qwenSettings();
    const pi = profile('pi-models.json').providers.ollama;
    assert.equal(pi.baseUrl, 'http://ollama:11434/v1');
    assert.equal(pi.models[0].id, qwen.model.name);
    assert.deepEqual(pi.models[0].input, ['text', 'image']);
    assert.equal(qwen.model.name, model);
    assert.equal(profile('goose.yaml').providers.ollama.model, model);
    assert.deepEqual(profile('pi-mcp.json').mcpServers, qwen.mcpServers);
    assert.ok(qwen.mcpServers.playwright.args.includes('--headless'));
    await selectCodingModel(directory);
    assert.equal(created.length, 1);

    process.env.LAB_MODEL = 'example/custom';
    delete process.env.AGENT_BROWSER;
    await selectCodingModel(directory);
    assert.equal(created.length, 1);
    assert.equal(settings().model, 'ollama/' + custom);
    assert.deepEqual(settings().providers.ollama.models[custom], {
        capabilities: { tools: false, input: ['text'] },
    });
    const switched = qwenSettings();
    const switchedPi = profile('pi-models.json');
    const switchedGoose = profile('goose.yaml');
    assert.equal(switchedGoose.providers.ollama.model, custom);
    assert.deepEqual(switchedPi.providers.ollama.models[0].input, ['text']);
    assert.equal(switchedPi.providers.ollama.models[0].id, custom);
    assert.deepEqual(profile('pi-mcp.json').mcpServers, {});
    assert.equal(switched.model.name, custom);

    process.env.LAB_MODEL = model;
    const errors = t.mock.method(console, 'error', () => {});
    const write = fs.writeFileSync;
    const failWrite = t.mock.method(fs, 'writeFileSync', (file, ...args) => {
        if (path.basename(file).startsWith('qwen.json.')) throw Error('disk full');
        return write(file, ...args);
    });
    await selectCodingModel(directory);
    failWrite.mock.restore();
    assert.deepEqual(errors.mock.calls.at(-1).arguments, ['Coding client configuration failed:', 'disk full']);
    assert.equal(settings().model, 'ollama/' + custom);
    assert.deepEqual(qwenSettings(), switched);
    assert.deepEqual(profile('pi-models.json'), switchedPi);
    assert.deepEqual(profile('goose.yaml'), switchedGoose);

    failCreate = true;
    savedContext = 4096;
    await selectCodingModel(directory);
    assert.equal(process.exitCode, 1);
    assert.deepEqual(errors.mock.calls.at(-1).arguments, ['Coding client configuration failed:', 'create failed']);
    assert.equal(settings().model, 'ollama/' + custom);
    assert.deepEqual(qwenSettings(), switched);

    failCreate = false;
    const config = inventory();
    config.context.set(model.toLowerCase(), null);
    await selectCodingModel(directory, config, { requested: model });
    assert.equal(created.at(-1).parameters.num_ctx, null);
    assert.equal(settings().providers.ollama.models[model].limit, undefined);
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
