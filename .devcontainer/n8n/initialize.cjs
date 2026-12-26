const fs = require('node:fs');
const path = require('node:path');
const { spawn, execFileSync } = require('node:child_process');
const { once } = require('node:events');
const { setTimeout: sleep } = require('node:timers/promises');

async function initialize() {
    const marker = '/home/node/.n8n/.ollama-lab-starter';
    if (fs.existsSync(marker)) return;

    // Let n8n initialize its database and encryption key before importing credentials.
    const server = spawn('n8n', ['start'], {
        env: { ...process.env, N8N_LISTEN_ADDRESS: '127.0.0.1' },
        stdio: 'inherit',
    });
    const stopped = once(server, 'close').catch(error => [null, null, error]);
    try {
        const deadline = Date.now() + 120000;
        let ready = false;
        while (server.pid && server.exitCode === null && server.signalCode === null && Date.now() < deadline) {
            try {
                const response = await fetch('http://127.0.0.1:5678/healthz/readiness',
                    { signal: AbortSignal.timeout(2000) });
                await response.body?.cancel();
                if (response.ok) {
                    ready = true;
                    break;
                }
            } catch {
                // The server is still starting.
            }
            await sleep(500);
        }
        if (!ready) throw Error('n8n did not initialize its storage.');
    } finally {
        server.kill();
        const [, , error] = await stopped;
        if (error) throw error;
    }

    for (const [command, file] of [['import:credentials', 'credentials.json'], ['import:workflow', 'workflow.json']]) {
        execFileSync('n8n', [command, '--input=' + path.join(__dirname, file)], { stdio: 'inherit' });
    }
    fs.writeFileSync(marker, '');
}

if (require.main === module) initialize().catch(error => {
    console.error('n8n starter setup:', error.message);
    process.exitCode = 1;
});
