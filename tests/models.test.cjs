const { test } = require('node:test');
const assert = require('node:assert/strict');
const http = require('node:http');
const { json } = require('node:stream/consumers');
const { inventory, api } = require('../.devcontainer/models.cjs');
const { createProxy } = require('../.devcontainer/ollama-proxy.cjs');
const { downloads } = require('../.devcontainer/run.cjs');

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
