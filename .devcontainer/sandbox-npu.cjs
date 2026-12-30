const http = require('node:http');
const fs = require('node:fs/promises');

const operations = {
    '/npu/models': {
        method: 'get',
        id: 'npu_models',
        summary: 'List installed NPU models',
        description: 'List only installed FastFlowLM models, with capabilities, suggested tasks and context settings. Use this to choose a model before processing an image or recording.',
    },
    '/npu/inspect-reference': {
        method: 'post',
        id: 'npu_inspect_reference',
        summary: 'Inspect a sandbox image on the NPU',
        description: 'Use an installed vision model to examine a local drawing, photo, screenshot or render. Ask about visible features, labels or dimension callouts.',
        properties: {
            image: { type: 'string', description: 'Image path under /sandbox, such as /sandbox/elevation.png. For a chat attachment, use its machine file path.' },
            question: { type: 'string', maxLength: 4000, description: 'What to inspect in the image.' },
            model: { type: 'string', description: 'Optional installed vision tag or Lemonade model ID. Get choices from npu_models.' },
        },
        required: ['image', 'question'],
    },
    '/npu/transcribe': {
        method: 'post',
        id: 'npu_transcribe',
        summary: 'Transcribe a sandbox WAV on the NPU',
        description: 'Transcribe a local recording with an installed FastFlowLM speech recognition model.',
        properties: {
            audio: { type: 'string', description: 'WAV file path under /sandbox. For a chat attachment, use its machine file path.' },
            language: { type: 'string', description: 'Optional two-letter language code.' },
            model: { type: 'string', description: 'Installed transcription model tag or ID. Defaults to Parakeet.' },
        },
        required: ['audio'],
    },
};

function sandboxSchema(openapi) {
    const paths = { ...openapi.paths };
    for (const [pathname, operation] of Object.entries(operations)) {
        const { method, id, summary, description, properties, required } = operation;
        paths[pathname] = {
            [method]: {
                operationId: id, summary, description,
                ...(properties && { requestBody: {
                    required: true,
                    content: { 'application/json': { schema: { type: 'object', properties, required } } },
                } }),
                responses: { 200: { description: 'Result' } },
            },
        };
    }
    return { ...openapi, paths };
}

async function requestBody(request) {
    const chunks = [];
    let length = 0;
    for await (const chunk of request) {
        length += chunk.length;
        if (length > 16384) throw Object.assign(Error('Keep the Sandbox NPU request under 16 KB.'), { status: 413 });
        chunks.push(chunk);
    }
    return Buffer.concat(chunks);
}

function createSandboxNpu({ keyFile = process.env.LAB_SANDBOX_KEY,
    terminal = 'http://sandbox:8000', cad = 'http://127.0.0.1:8765' } = {}) {
    return http.createServer(async (req, res) => {
        function reply(status, body) {
            res.writeHead(status, { 'Content-Type': 'application/json' });
            res.end(JSON.stringify(body));
        }
        try {
            const key = (await fs.readFile(keyFile, 'utf8')).trim();
            if (!key || req.headers.authorization !== 'Bearer ' + key) {
                return reply(401, { error: 'Invalid or missing Sandbox API key.' });
            }
            const pathname = new URL(req.url, 'http://localhost').pathname;
            if (pathname === '/openapi.json' && req.method === 'GET') {
                const spec = await fetch(terminal + '/terminal-openapi.json', {
                    headers: { authorization: req.headers.authorization },
                    signal: AbortSignal.timeout(10000),
                });
                if (!spec.ok) return reply(spec.status, { error: 'Sandbox terminal tool discovery failed.' });
                return reply(200, sandboxSchema(await spec.json()));
            }
            const operation = Object.hasOwn(operations, pathname) && operations[pathname];
            if (!operation || operation.method.toUpperCase() !== req.method) {
                return reply(404, { error: 'Unknown Sandbox NPU operation.' });
            }
            const result = await fetch(cad + '/sandbox' + pathname, {
                method: req.method,
                ...(req.method === 'POST' && {
                    headers: { 'Content-Type': 'application/json' },
                    body: await requestBody(req),
                }),
                signal: AbortSignal.timeout(210000),
            });
            reply(result.status, await result.json());
        } catch (error) {
            if (!res.destroyed) reply(error.status || 502, { error: `Sandbox NPU: ${error.message}` });
        }
    });
}

module.exports = { createSandboxNpu };
