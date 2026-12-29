// Runs with desktop VS Code's bundled Node runtime on Ubuntu and Windows.
const cp = require('node:child_process');
const crypto = require('node:crypto');
const fs = require('node:fs');
const net = require('node:net');
const os = require('node:os');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { createInterface } = require('node:readline');

const root = path.dirname(__dirname);
const windows = process.platform === 'win32';
const extension = 'ms-vscode-remote.remote-containers';
const checkoutKey = crypto.createHash('sha256').update(root).digest('hex').slice(0, 20);
// Keep the undo record compatible with previous launches of this checkout.
const stateFile = path.join(os.homedir(), '.ollama-python-lab', checkoutKey, 'state.json');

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

function readState() {
    return fs.existsSync(stateFile) ? JSON.parse(fs.readFileSync(stateFile, 'utf8')) : {};
}

function saveState(state) {
    fs.mkdirSync(path.dirname(stateFile), { recursive: true });
    fs.writeFileSync(stateFile + '.tmp', JSON.stringify(state), { mode: 0o600 });
    fs.renameSync(stateFile + '.tmp', stateFile);
}

function desktopStatus() {
    return JSON.parse(output('docker', ['desktop', 'status', '--format', 'json'])).Status.toLowerCase();
}

function prepareEngine(state, win = windows, save = saveState) {
    if (win) {
        const status = desktopStatus();
        if (status === 'stopped') {
            state.previous_context ??= output('docker', ['context', 'show']);
            state.started_desktop = true;
            save(state);
            run('docker', ['desktop', 'start']);
        } else if (status !== 'running') {
            throw new Error(`Docker Desktop is ${status}. Retry after startup finishes.`);
        }
        const current = run('docker', ['--context', 'default', 'info', '--format', '{{.OSType}}'],
            { capture: true, allowFailure: true });
        if (current.stdout.trim() === 'windows') {
            if (query('default', 'ps', '-q')) throw new Error('Stop Windows containers before switching to Linux containers.');
            state.previous_context ??= output('docker', ['context', 'show']);
            state.switched_engine = true;
            save(state);
            run('docker', ['desktop', 'engine', 'use', 'linux']);
        }
    } else {
        if (output('systemctl', ['show', 'docker.service', '-p', 'LoadState', '--value']) !== 'loaded') {
            throw new Error('Install native Docker Engine and its Compose plugin for Ubuntu.');
        }
        if (!active('docker.service')) {
            state.started_units ??= ['docker.socket', 'docker.service'].filter(unit => !active(unit));
            save(state);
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

function undo(state, win = windows) {
    if (!Object.keys(state).length) return console.log('Setup has no recorded host changes to undo.');
    const running = win ? desktopStatus() === 'running' : active('docker.service');
    const windowsMode = win && running && state.switched_engine && query('default', 'info', '--format', '{{.OSType}}') === 'windows';
    if (running && query(windowsMode ? 'default' : defaultEngine(win), 'ps', '-q')) {
        throw new Error('Close the dev container and stop remaining workloads on this engine before undoing startup.');
    }
    if (win) {
        const current = output('docker', ['context', 'show']);
        if (running && state.switched_engine && !windowsMode) run('docker', ['desktop', 'engine', 'use', 'windows']);
        if (running && state.started_desktop) run('docker', ['desktop', 'stop']);
        if (current === 'desktop-linux' || current === state.previous_context) run('docker', ['context', 'use', state.previous_context]);
    } else {
        const units = ['docker.socket', 'docker.service'].filter(unit => state.started_units.includes(unit));
        if (units.length) run('sudo', ['systemctl', 'stop', ...units]);
    }
    fs.rmSync(stateFile, { force: true });
    console.log('Restored the previous Docker backend settings.');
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
    if (!windows) return run(process.env.LAB_VSCODE_CLI || 'code', args, options);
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

function belongsToCheckout(container, directory) {
    return samePath(container.directory, directory) && (!container.owner || samePath(container.owner, root));
}

function resetN8nPassword(context = defaultEngine(windows)) {
    const directory = path.join(root, '.devcontainer');
    const containers = composeContainers(context);
    const projects = new Set(containers.filter(c => c.service === 'n8n' && c.state === 'running'
        && belongsToCheckout(c, directory)).map(c => c.project));
    if (!projects.size) throw new Error('Open the devcontainer and start n8n before resetting its owner password.');
    if (projects.size > 1) throw new Error('Close the other running devcontainer profiles before resetting the n8n password.');
    const [project] = projects;
    if (containers.some(c => c.project === project && !belongsToCheckout(c, directory))) {
        throw new Error(`Another checkout also uses Compose project ${project}.`);
    }

    const compose = ['compose', '-p', project, '-f', path.join(directory, 'docker-compose.yml')];
    docker(context, ...compose, 'exec', 'n8n', 'node', '/opt/ollama-lab-n8n/reset-password.cjs');
    docker(context, ...compose, 'restart', 'n8n');
    console.log('n8n restarted. Sign in with the new password.');
}

function profileDirectory(selected, win = windows) {
    if (selected === 'cpu') return '';
    if (win) return 'windows-amd';
    const device = fs.statSync('/dev/accel/accel0', { throwIfNoEntry: false });
    if (device?.isCharacterDevice()) {
        try {
            const pciDevice = fs.readFileSync('/sys/class/accel/accel0/device/device', 'utf8').trim();
            if (pciDevice === '0x17f0') return 'linux-amd-npu';
        } catch (error) {
            if (error.code !== 'ENOENT') throw error;
        }
    }
    return 'linux-amd';
}

function openContainer(mode) {
    if (!['auto', 'gpu', 'cpu'].includes(mode)) throw new Error('Use MODE=auto, MODE=gpu or MODE=cpu for make devcontainer.');
    const location = code(['--locate-extension', extension], { capture: true, allowFailure: true }).stdout.trim();
    if (!location || !fs.existsSync(location)) throw new Error(`Install Dev Containers with code --install-extension ${extension}.`);
    const context = prepareEngine(readState());
    const selected = selectMode(mode);
    const directory = path.join(root, '.devcontainer', profileDirectory(selected));
    const config = path.join(directory, 'devcontainer.json');
    const profile = JSON.parse(fs.readFileSync(config, 'utf8'));
    const files = profile.dockerComposeFile.flatMap(file => ['-f', path.resolve(directory, file)]);
    const project = JSON.parse(query(context, 'compose', ...files, 'config', '--format', 'json')).name;
    if (composeContainers(context).some(c => c.project === project && (c.owner && !samePath(c.owner, root)
            || c.directory && !samePath(c.directory, path.join(root, '.devcontainer'))))) {
        throw new Error(`Compose project ${project} already belongs to a different checkout.`);
    }
    console.log(`Opening ${profile.name} in VS Code on Docker context ${context} …`);
    code(['--reuse-window', '--folder-uri', editorUri(root, config, context)]);
}

function cleanupEngine(context = process.env.PURGE_CONTEXT || defaultEngine(windows)) {
    if (!['default', 'desktop-linux'].includes(context)) throw new Error('Use PURGE_CONTEXT=default or desktop-linux.');
    const endpoint = query(context, 'context', 'inspect', context, '--format', '{{ (index .Endpoints "docker").Host }}');
    if (!/^(unix:\/\/\/|npipe:\/\/\/\/\.\/pipe\/)/.test(endpoint)) throw new Error(`Cleanup requires a local Docker socket. Found ${endpoint}.`);
    return context;
}

function cleanDevcontainer() {
    const context = cleanupEngine();
    const directory = path.join(root, '.devcontainer');
    const containers = composeContainers(context);
    const belongsHere = c => belongsToCheckout(c, directory);
    const projects = new Set(containers.filter(belongsHere).map(c => c.project));
    const workspaceImages = new Set();
    for (const project of projects) {
        const members = containers.filter(c => c.project === project);
        if (!members.every(belongsHere)) throw new Error(`Another checkout also uses Compose project ${project}. Cleanup stopped.`);
        for (const c of members) {
            if (c.service === 'workspace' && c.image.startsWith('vsc-')) workspaceImages.add(c.image);
        }
    }
    for (const project of projects) {
        const files = ['-f', path.join(directory, 'docker-compose.yml')];
        if (containers.some(c => c.project === project && c.service === 'lemonade')) {
            files.push('-f', path.join(directory, 'linux-amd', 'docker-compose.yml'),
                '-f', path.join(directory, 'linux-amd-npu', 'docker-compose.yml'));
        }
        docker(context, 'compose', '-p', project, ...files, 'down', '--rmi', 'local');
    }
    for (const image of workspaceImages) {
        if (query(context, 'image', 'ls', '-q', image) && !query(context, 'ps', '-aq', '--filter', 'ancestor=' + image)) {
            docker(context, 'image', 'rm', image);
        }
    }
    console.log(projects.size ? 'Cleaned this checkout’s dev containers. Model volumes are available for the next build.'
        : 'No dev containers found for this checkout.');
}

function purgeContexts(win, selected) {
    if (selected || win) return [cleanupEngine(selected || defaultEngine(win))];
    const registered = lines(output('docker', ['context', 'ls', '--format', '{{.Name}}']));
    const contexts = ['default'];
    if (registered.includes('desktop-linux')) contexts.push('desktop-linux');
    return contexts.map(context => cleanupEngine(context));
}

async function confirmPurge(contexts, input) {
    const confirmation = 'purge ' + contexts.join(' ');
    console.log(`This stops every container and permanently deletes images, build cache, unused networks and local volumes for every project on ${contexts.join(' and ')}, including Ollama models and databases.`);
    process.stdout.write(`Type '${confirmation}' to continue: `);
    let answer;
    const prompt = createInterface({ input });
    try {
        for await (const line of prompt) { answer = line; break; }
    } finally { prompt.close(); }
    // Code.exe can receive an empty stdin even when attached to a Windows console.
    if (answer === undefined && windows && input === process.stdin && !input.isTTY && process.stdout.isTTY) {
        const consoleInput = await fs.promises.open('\\\\.\\CONIN$');
        try {
            // A single read avoids leaving a second console read pending after the prompt.
            const { buffer, bytesRead } = await consoleInput.read(Buffer.alloc(256));
            answer = /^([^\r\n]*)\r?\n$/.exec(buffer.toString('utf8', 0, bytesRead))?.[1];
        } finally { await consoleInput.close(); }
    }
    if (answer !== confirmation) throw new Error('Cleanup cancelled.');
}

function purgeEngine(context, win) {
    console.log(`Cleaning Docker context ${context}`);
    const running = lines(query(context, 'container', 'ls', '--quiet'));
    for (let start = 0; start < running.length; start += 100) docker(context, 'container', 'stop', ...running.slice(start, start + 100));
    docker(context, 'system', 'prune', '--all', '--force');
    docker(context, 'volume', 'prune', '--all', '--force');
    docker(context, 'system', 'df');
    if (query(context, 'container', 'ls', '--all', '--quiet')) throw new Error('Containers remain. Check for automatically restarted workloads.');
    if (win && context === 'desktop-linux') {
        const disk = path.join(process.env.LOCALAPPDATA || path.join(os.homedir(), 'AppData', 'Local'),
            'Docker', 'wsl', 'disk', 'docker_data.vhdx');
        console.log(`
Docker cleanup complete. Windows may still reserve space for Docker Desktop's WSL 2 virtual disk.
To reclaim space manually, verify the disk location in Docker Desktop > Settings > Resources > Advanced.
Save work in all WSL distributions and quit Docker Desktop. Open PowerShell as Administrator and run

  wsl --shutdown
  diskpart

At the DISKPART prompt, use the verified VHDX path in the first command.

  select vdisk file="${fs.existsSync(disk) ? disk : '<full path to Docker Desktop VHDX>'}"
  compact vdisk
  exit

Wait for compaction to finish before restarting Docker Desktop.`);
    }
}

async function cleanDocker(input = process.stdin, win = windows, selected = process.env.PURGE_CONTEXT) {
    const contexts = purgeContexts(win, selected);
    const engines = new Map();
    for (const context of contexts) {
        try {
            const id = query(context, 'info', '--format', '{{.ID}}');
            if (!id) throw new Error('Docker returned an empty engine ID.');
            if (engines.has(id)) {
                console.log(`${context} shares the engine already listed for ${engines.get(id)}.`);
                continue;
            }
            engines.set(id, context);
            console.log(`Docker disk usage on ${context}`);
            docker(context, 'system', 'df');
        } catch (error) {
            throw new Error(`Cannot inspect ${context}. Start or check this engine, or select a single engine with PURGE_CONTEXT.\n${error.message}`);
        }
    }
    await confirmPurge(contexts, input);
    const failures = [];
    for (const [id, context] of engines) {
        try {
            if (query(context, 'info', '--format', '{{.ID}}') !== id) throw new Error('The Docker engine changed after confirmation.');
            purgeEngine(context, win);
        } catch (error) {
            failures.push(`${context}: ${error.message}`);
        }
    }
    if (failures.length) throw new Error(failures.join('\n'));
}

async function main(action, mode = 'auto') {
    if (action === undefined || ['help', '--help', '-h'].includes(action)) {
        console.log(`host.cjs <command>
  open [auto|gpu|cpu] Open the devcontainer in the current VS Code window. Auto prefers GPU.
  reset-password      Set a new password for the local n8n owner and restart n8n.
  undo                Restore Docker settings changed by setup.
  devcontainer-clean  Remove this checkout's dev containers and local workspace images.
  docker-clean-all    Purge native Docker and registered Docker Desktop on Ubuntu, or Docker Desktop on Windows/WSL.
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
        switch (action) {
        case 'open': return openContainer(mode);
        case 'reset-password': return resetN8nPassword();
        case 'undo': return undo(readState());
        case 'devcontainer-clean': return cleanDevcontainer();
        case 'docker-clean-all': return await cleanDocker();
        default: throw new Error('Unknown host command: ' + action + '. Run make help to see the available targets.');
        }
    } finally { lock.close(); }
}

module.exports = {
    prepareEngine, undo, editorUri, windowsCodeCli, cleanDocker, cleanDevcontainer,
    selectMode, profileDirectory, resetN8nPassword,
};
if (require.main === module) main(...process.argv.slice(2)).catch(error => {
    console.error(error.message);
    process.exitCode = 1;
});
