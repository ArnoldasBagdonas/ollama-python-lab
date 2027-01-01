// Selects the devcontainer profile and dispatches host commands using VS Code's bundled Node.
const cp = require('node:child_process');
const crypto = require('node:crypto');
const fs = require('node:fs');
const net = require('node:net');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { cleanDocker, cleanDevcontainer, cleanModelStorage } = require('./docker-cleanup.cjs');

const directory = path.dirname(__dirname);
const root = path.dirname(directory);
const windows = process.platform === 'win32';
const extension = 'ms-vscode-remote.remote-containers';
const checkoutKey = crypto.createHash('sha256').update(root).digest('hex').slice(0, 20);
const cleanupCommands = {
    'devcontainer-clean': cleanDevcontainer,
    'model-storage-clean': cleanModelStorage,
    'docker-clean-all': cleanDocker,
};

function run(command, args, { capture = false, allowFailure = false, env = process.env } = {}) {
    const result = cp.spawnSync(command, args, {
        encoding: 'utf8', env, cwd: root,
        stdio: capture ? ['inherit', 'pipe', 'pipe'] : 'inherit',
    });
    if (result.error) {
        if (result.error.code === 'ENOENT') throw new Error(`Install ${command} and make it available on PATH.`);
        throw result.error;
    }
    if (!allowFailure && result.status !== 0) {
        throw new Error(result.stderr?.trim() || `${command} ${args[0]} failed (exit ${result.status}).`);
    }
    return result;
}

const output = (command, args) => run(command, args, { capture: true }).stdout.trim();
const lines = text => text.split(/\r?\n/).filter(Boolean);
const docker = (context, ...args) => run('docker', ['--context', context, ...args]);
const query = (context, ...args) => output('docker', ['--context', context, ...args]);
const active = unit => run('systemctl', ['is-active', '--quiet', unit], { allowFailure: true }).status === 0;
const defaultEngine = win => win ? 'desktop-linux' : 'default';

function desktopStatus() {
    return JSON.parse(output('docker', ['desktop', 'status', '--format', 'json'])).Status.toLowerCase();
}

function prepareEngine(win = windows) {
    if (win) {
        const status = desktopStatus();
        if (status === 'stopped') {
            run('docker', ['desktop', 'start']);
        } else if (status !== 'running') {
            throw new Error(`Docker Desktop is ${status}. Retry after startup finishes.`);
        }
        const current = run('docker', ['--context', 'default', 'info', '--format', '{{.OSType}}'],
            { capture: true, allowFailure: true });
        if (current.stdout.trim() === 'windows') {
            if (query('default', 'ps', '-q')) throw new Error('Stop Windows containers before switching to Linux containers.');
            run('docker', ['desktop', 'engine', 'use', 'linux']);
        }
    } else {
        if (output('systemctl', ['show', 'docker.service', '-p', 'LoadState', '--value']) !== 'loaded') {
            throw new Error('Install native Docker Engine and its Compose plugin for Ubuntu.');
        }
        if (!active('docker.service')) {
            run('sudo', ['systemctl', 'start', 'docker.service']);
        }
    }
    const context = defaultEngine(win);
    const server = JSON.parse(query(context, 'info', '--format', '{{json .}}'));
    if (server.OSType !== 'linux' || (win && !/microsoft/i.test(server.KernelVersion))) {
        throw new Error('Select Linux containers and the WSL 2 engine in Docker Desktop, apply and restart.');
    }
    if (!win && /docker desktop/i.test(server.OperatingSystem)) throw new Error('Select native Docker Engine for the default context.');
    query(context, 'compose', 'version');
    return context;
}

function gpuIssue(win) {
    if (win) {
        const displays = run('pnputil.exe', ['/enum-devices', '/class', 'Display', '/connected'],
            { capture: true, allowFailure: true });
        if (displays.status !== 0 || !/PCI\\VEN_1002&/i.test(displays.stdout)) {
            return 'No AMD display adapter was detected on Windows.';
        }
        const result = run('wsl.exe', ['-d', 'docker-desktop', '--exec', 'sh', '-c',
            'test -c /dev/dxg && test -r /usr/lib/wsl/lib/libdxcore.so'], { capture: true, allowFailure: true });
        if (result.status !== 0) return 'Docker Desktop cannot see the WSL 2 GPU device and DXCore library.';
    } else {
        const dri = '/dev/dri';
        const found = fs.existsSync(dri) && fs.readdirSync(dri).some(name => {
            const vendor = path.join('/sys/class/drm', name, 'device/vendor');
            return /^renderD\d+$/.test(name) && fs.statSync(path.join(dri, name), { throwIfNoEntry: false })?.isCharacterDevice()
                && fs.existsSync(vendor) && fs.readFileSync(vendor, 'utf8').trim() === '0x1002';
        });
        if (!found || !fs.statSync('/dev/kfd', { throwIfNoEntry: false })?.isCharacterDevice()) {
            return 'Linux does not expose /dev/kfd and an AMD render node.';
        }
    }
}

function selectMode(mode, win = windows) {
    if (mode === 'cpu') return 'cpu';
    const issue = gpuIssue(win);
    if (!issue) return 'gpu';
    if (mode === 'gpu') throw new Error(issue + ' Use MODE=cpu to open the CPU profile.');
    console.log(issue + ' Opening the CPU profile.');
    return 'cpu';
}

function windowsCodeCli(runtime) {
    const install = path.win32.dirname(runtime);
    const bin = path.win32.join(install, 'bin');
    const launcher = path.win32.join(bin, 'code.cmd');
    if (fs.existsSync(launcher)) {
        // The launcher selects the current resources directory on versioned installs.
        const entry = fs.readFileSync(launcher, 'utf8')
            .match(/"%~dp0(\.\.\\(?:[^"\\\r\n]+\\)?resources\\app\\out\\cli\.js)"/i)?.[1];
        if (entry) {
            const cli = path.win32.resolve(bin, entry);
            if (fs.existsSync(cli)) return cli;
        }
    }
    const cli = path.win32.join(install, 'resources', 'app', 'out', 'cli.js');
    if (!fs.existsSync(cli)) throw new Error(`Could not locate the VS Code CLI next to ${runtime}.`);
    return cli;
}

function code(args, options) {
    if (!windows) return run('code', args, options);
    // Launch the Windows CLI directly, including when the checkout is a WSL UNC path.
    const cli = windowsCodeCli(process.execPath);
    return run(process.execPath, [cli, ...args], { ...options, env: { ...process.env, ELECTRON_RUN_AS_NODE: '1' } });
}

function editorUri(folder, config, context, win = windows) {
    const file = pathToFileURL(config, { windows: win });
    const authority = {
        hostPath: folder, settings: { context },
        configFile: { scheme: 'file', authority: file.host, path: decodeURIComponent(file.pathname) },
    };
    return 'vscode-remote://dev-container+' + Buffer.from(JSON.stringify(authority)).toString('hex') + '/workspace';
}

const composeLabel = 'com.docker.compose.';
function samePath(a, b) { return !!a && path.relative(a, b) === ''; }

// Keep actual Compose project names, including the ones VS Code assigns to CPU profiles.
function composeContainers(context) {
    const fields = ['project', 'project.working_dir', 'service'].map(label => `{{json (.Label "${composeLabel}${label}")}}`);
    const format = '[' + [...fields, '{{json (.Label "devcontainer.local_folder")}}', '{{json .Image}}',
        '{{json .State}}'].join(',') + ']';
    return lines(query(context, 'ps', '-a', '--filter', 'label=' + composeLabel + 'project', '--format', format))
        .map(row => {
            const [project, directory, service, owner, image, state] = JSON.parse(row);
            return { project, directory, service, owner, image, state };
        });
}

function belongsToCheckout(container) {
    return samePath(container.directory, directory) && (!container.owner || samePath(container.owner, root));
}

const dockerHost = { directory, composeContainers, belongsToCheckout, defaultEngine, docker, query, output };

function recoverAccount(app, context = defaultEngine(windows)) {
    if (!['n8n', 'open-webui'].includes(app)) throw new Error('Use APP=n8n or APP=open-webui.');
    const service = app === 'n8n' ? 'n8n' : 'workspace';
    const name = app === 'n8n' ? 'n8n' : 'Open WebUI';
    const containers = composeContainers(context);
    const projects = new Set(containers.filter(c => c.service === service && c.state === 'running'
        && belongsToCheckout(c)).map(c => c.project));
    if (!projects.size) throw new Error(`Open the devcontainer and initialize ${name} before recovering its account.`);
    if (projects.size > 1) throw new Error(`Close the other running devcontainer profiles before recovering the ${name} account.`);
    const [project] = projects;
    if (containers.some(c => c.project === project && !belongsToCheckout(c))) {
        throw new Error(`Another checkout also uses Compose project ${project}.`);
    }

    const compose = ['compose', '-p', project, '-f', path.join(directory, 'docker-compose.yml')];
    if (app === 'open-webui') {
        return docker(context, ...compose, 'exec', service, 'node',
            '/opt/ollama-lab/.devcontainer/workspace/lab-commands.cjs', 'recover-open-webui');
    }
    docker(context, ...compose, 'exec', service, 'node', '/opt/ollama-lab-n8n/n8n-owner.cjs');
    docker(context, ...compose, 'restart', service);
    console.log('n8n restarted. Sign in with the new password.');
}

function profileDirectory(selected, win = windows) {
    if (selected === 'cpu') return '';
    return win ? 'windows-amd' : 'linux-amd';
}

function prepareModelVolume(context, volume) {
    if (!volume?.external) return;
    const names = lines(query(context, 'volume', 'ls', '--format', '{{.Name}}'));
    if (!names.includes(volume.name)) {
        docker(context, 'volume', 'create', '--driver', 'local', '--label', 'io.ollama-lab.model-store=shared-ollama', volume.name);
    }
}

function openContainer(mode) {
    if (!['auto', 'gpu', 'cpu'].includes(mode)) throw new Error('Use MODE=auto, MODE=gpu or MODE=cpu for make devcontainer.');
    const location = code(['--locate-extension', extension], { capture: true, allowFailure: true }).stdout.trim();
    if (!location || !fs.existsSync(location)) throw new Error(`Install Dev Containers with code --install-extension ${extension}.`);
    const context = prepareEngine();
    const selected = selectMode(mode);
    const directory = path.join(root, '.devcontainer', profileDirectory(selected));
    const config = path.join(directory, 'devcontainer.json');
    const profile = JSON.parse(fs.readFileSync(config, 'utf8'));
    const files = profile.dockerComposeFile.flatMap(file => ['-f', path.resolve(directory, file)]);
    const projectConfig = JSON.parse(query(context, 'compose', ...files, 'config', '--format', 'json'));
    const project = projectConfig.name;
    if (composeContainers(context).some(c => c.project === project && (c.owner && !samePath(c.owner, root)
            || c.directory && !samePath(c.directory, path.join(root, '.devcontainer'))))) {
        throw new Error(`Compose project ${project} already belongs to a different checkout.`);
    }
    prepareModelVolume(context, projectConfig.volumes?.['ollama-data']);
    console.log(`Opening ${profile.name} in VS Code on Docker context ${context} …`);
    code(['--reuse-window', '--folder-uri', editorUri(root, config, context)]);
}

async function main(action, argument) {
    if (action === undefined || ['help', '--help', '-h'].includes(action)) {
        console.log(`devcontainer-cli.cjs <command>
  open [auto|gpu|cpu] Open the devcontainer in the current VS Code window. Auto prefers GPU.
  recover-account      Recover a local account. Set APP=n8n or APP=open-webui via make.
  devcontainer-clean [--preview]  Remove this checkout's dev containers and local workspace images.
  model-storage-clean [--preview] Clear the known native Docker and archived ComfyUI model stores.
  docker-clean-all [--preview]  Purge native Docker and registered Docker Desktop on Ubuntu, or Docker Desktop on Windows/WSL.
                      Type the displayed confirmation. Set PURGE_CONTEXT to select one engine.

Run make help for the corresponding Make targets.`);
        return;
    }
    // Drop inherited Docker routing and Electron's CLI-only mode for child applications.
    for (const key of ['DOCKER_CONTEXT', 'DOCKER_HOST', 'DOCKER_TLS_VERIFY', 'DOCKER_CERT_PATH', 'ELECTRON_RUN_AS_NODE']) delete process.env[key];
    // OS-owned IPC addresses are released even if Make is interrupted.
    const lock = net.createServer(socket => socket.destroy());
    const address = windows ? '\\\\.\\pipe\\ollama-lab-' + checkoutKey : '\0ollama-lab-' + checkoutKey;
    await new Promise((resolve, reject) => {
        lock.once('error', error => reject(error.code === 'EADDRINUSE' ? new Error('Another host command is running for this checkout.') : error));
        lock.listen(address, resolve);
    });
    try {
        if (Object.hasOwn(cleanupCommands, action)) {
            if (argument !== undefined && argument !== '--preview') throw new Error('Use PREVIEW=1 to preview cleanup.');
            return await cleanupCommands[action](dockerHost, { preview: argument === '--preview' });
        }
        switch (action) {
        case 'open': return openContainer(argument ?? 'auto');
        case 'recover-account': return recoverAccount(process.env.LAB_RECOVERY_APP);
        default: throw new Error('Unknown host command: ' + action + '. Run make help to see the available targets.');
        }
    } finally { lock.close(); }
}

module.exports = {
    prepareEngine, prepareModelVolume, editorUri, windowsCodeCli, dockerHost,
    selectMode, profileDirectory, recoverAccount,
};
if (require.main === module) main(...process.argv.slice(2)).catch(error => {
    console.error(error.message);
    process.exitCode = 1;
});
