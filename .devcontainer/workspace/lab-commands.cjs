// Initializes workspace state and dispatches the lab commands run inside the devcontainer.
const fs = require('node:fs');
const net = require('node:net');
const path = require('node:path');
const { randomBytes } = require('node:crypto');
const { spawn, execFileSync, spawnSync } = require('node:child_process');
const readline = require('node:readline');
const { setTimeout: sleep } = require('node:timers/promises');
const { OLLAMA, api, inventory, showModelCatalog, ollamaModelAction } = require('./ollama-models.cjs');
const { configureCline, initializeProfiles, selectCodingModel } = require('./agent-client-profiles.cjs');

const STATE = '/var/lib/ollama-lab-webui';
const VENV = '/opt/open-webui';
const run = (file, ...args) => execFileSync(file, args, { stdio: 'inherit' });

const webUI = { service: 'webui', name: 'Open WebUI', url: 'http://127.0.0.1:3000' };
const screen = { service: 'cad-screen', name: 'Sandbox CAD desktop',
    url: 'http://127.0.0.1:6080/vnc.html?autoconnect=true' };
const workspaceScreen = { service: 'workspace-cad-screen', name: 'Workspace CAD desktop',
    url: 'http://127.0.0.1:6081/vnc.html?autoconnect=true' };
const n8n = { service: 'n8n', name: 'n8n', url: 'http://127.0.0.1:5678' };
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

async function startWebUI() {
    execFileSync('mountpoint', ['-q', STATE]);
    const executable = VENV + '/bin/open-webui';
    if (!fs.existsSync(executable)) {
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
            ...process.env, DATA_DIR: data, STATIC_DIR: path.join(data, 'static'), OLLAMA_BASE_URL: OLLAMA,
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

async function openWebUI(reuse = false) {
    if (!reuse || !await ready(webUI.url + '/ready')) await startWebUI();
    runWebUIPython('../webui-sandbox/register-with-webui.py');
    return openBrowser(webUI);
}

function runWebUIPython(script) {
    run('mountpoint', '-q', STATE);
    if (!fs.existsSync(data)) throw Error('Start Open WebUI with make webui to initialize its data directory.');
    execFileSync('flock', [STATE + '/install.lock', VENV + '/bin/python', path.join(__dirname, script)], {
        stdio: 'inherit', cwd: data, env: { ...process.env, DATA_DIR: data },
    });
}

async function openCadDesktop(target = 'sandbox', app = '') {
    if (!['sandbox', 'workspace'].includes(target)) throw Error('Use TARGET=sandbox or TARGET=workspace.');
    if (!['', 'freecad', 'kicad'].includes(app)) throw Error('Use APP=freecad or APP=kicad.');
    if (target === 'workspace') {
        execFileSync('bash', [path.join(__dirname, '../screen/desktop-session.sh')], {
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

async function main(action) {
    if (action === 'init') return setup();
    if (action === 'init-locked') return initializeWorkspace();
    if (action === 'recover-open-webui') return runWebUIPython('../account-recovery/open-webui.py');
    if (action === 'n8n') return openN8n();
    if (action === 'webui') return openWebUI(true);
    if (action === 'screen') return openCadDesktop(process.env.CAD_SCREEN_TARGET, process.env.CAD_SCREEN_APP);
    if (!action && process.env.LAB_ACTION) return ollamaModelAction(process.env.LAB_ACTION);
    const config = inventory();
    const installed = await showModelCatalog(config);
    run('mountpoint', '-q', STATE);
    await selectCodingModel(STATE, config, { installed });
    const results = await Promise.allSettled([openN8n(), openWebUI()]);
    for (const result of results) {
        if (result.status === 'rejected') {
            console.error(result.reason.message);
            process.exitCode = 1;
        }
    }
}

function initializeWorkspace() {
    if (!process.env.GIT_DIR || !process.env.GIT_WORK_TREE) throw Error('Missing container Git workspace.');
    if (spawnSync('git', ['rev-parse', '--verify', 'HEAD'], { stdio: 'ignore' }).status !== 0) {
        run('git', 'init', '--quiet', '--initial-branch=agent');
        run('git', 'config', '--local', 'user.name', 'Lab Agent');
        run('git', 'config', '--local', 'user.email', 'agent@localhost');
        run('git', 'config', '--local', 'credential.helper', '');
        run('git', 'config', '--local', 'core.excludesFile', '/opt/ollama-lab/.gitignore');
        run('git', 'add', '-A');
        run('git', '-c', 'commit.gpgSign=false', 'commit', '--quiet', '--allow-empty', '-m', 'Workspace baseline');
    }
    initializeProfiles(STATE);
    if (process.env.LAB_SANDBOX_KEY) {
        const key = process.env.LAB_SANDBOX_KEY;
        const directory = path.dirname(key);
        run('mountpoint', '-q', directory);
        run('sudo', '-n', 'chown', process.getuid() + ':' + process.getgid(), directory);
        if (!fs.existsSync(key)) {
            const temporary = key + '.' + randomBytes(8).toString('hex');
            try {
                fs.writeFileSync(temporary, randomBytes(32).toString('hex'), { mode: 0o644, flag: 'wx' });
                fs.renameSync(temporary, key);
            } finally {
                fs.rmSync(temporary, { force: true });
            }
        }
    }
}

async function setup() {
    run('mountpoint', '-q', STATE);
    await configureCline();
    if (fs.statSync(STATE).uid !== process.getuid()) {
        run('sudo', '-n', 'chown', '-hR', process.getuid() + ':' + process.getgid(), STATE);
    }
    run('flock', STATE + '/install.lock', process.execPath, __filename, 'init-locked');
}

if (require.main === module) main(process.argv[2]).catch(error => {
    console.error('Lab:', error.message, error.cause?.message ?? '');
    process.exitCode = 1;
});
