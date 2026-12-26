const http = require('node:http');
const net = require('node:net');
const { json } = require('node:stream/consumers');
const { inventory, api, tag, cappedContext } = require('./models.cjs');

function createProxy(upstream = 'http://ollama-direct:11434', readConfig = inventory) {
    const target = new URL(upstream);
    return http.createServer(async (req, res) => {
        function fail(error) {
            if (res.destroyed) return;
            if (res.headersSent) return res.destroy();
            res.writeHead(error.status || 502, { 'Content-Type': 'application/json' });
            res.end(JSON.stringify({ error: error.message }));
        }
        try {
            const headers = { ...req.headers, host: target.host };
            let body;
            if (req.method === 'POST' && /^\/api\/(chat|generate)\/?(\?|$)/.test(req.url)) {
                const input = await json(req);
                const limit = readConfig().context.get(tag(input.model).toLowerCase());
                if (limit) {
                    const show = await api('show', { model: input.model }, upstream);
                    input.options ??= {};
                    input.options.num_ctx = cappedContext(limit, show.model_info);
                } else {
                    // Cline may send a fixed value even when the user wants Ollama's default.
                    delete input.options?.num_ctx;
                }
                body = Buffer.from(JSON.stringify(input));
                delete headers['transfer-encoding'];
                headers['content-length'] = body.length;
            }
            if (res.destroyed) return;
            const out = http.request(target, { method: req.method, path: req.url, headers }, response => {
                res.writeHead(response.statusCode, response.headers);
                response.on('error', fail).pipe(res);
            });
            out.on('error', fail);
            res.on('close', () => out.destroy());
            if (body) out.end(body);
            else req.pipe(out);
        } catch (error) {
            fail(error);
        }
    });
}

if (require.main === module) {
    createProxy().listen(11434, '127.0.0.1');
    // VS Code forwards the loopback ports, including WebSocket traffic.
    for (const [port, host] of [[5678, 'n8n'], [6080, 'sandbox']]) {
        net.createServer(browser => {
            const upstream = net.connect(port, host);
            browser.on('error', () => upstream.destroy());
            upstream.on('error', () => browser.destroy());
            browser.on('close', () => upstream.destroy());
            upstream.on('close', () => browser.destroy());
            browser.pipe(upstream).pipe(browser);
        }).listen(port, '127.0.0.1');
    }
    if (process.env.LAB_NPU_URL) require('./sandbox-npu.cjs').createSandboxNpu().listen(8766, '0.0.0.0');
}
module.exports = { createProxy };
