// Handles checkout, model-storage, and engine-wide cleanup on the host.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { createInterface } = require('node:readline');

const windows = process.platform === 'win32';
const lines = text => text.split(/\r?\n/).filter(Boolean);
const nativeContext = 'default';
const labModelVolumes = [
    { project: 'ollama-python-lab-n8n-linux-amd', key: 'ollama-data', subdirectory: '/models', shared: true },
    { project: 'ollama-python-lab-linux-amd', key: 'ollama-data', subdirectory: '/models' },
    { project: 'ollama-python-lab-linux-amd', key: 'fastflowlm-models', subdirectory: '' },
];

function cleanupEngine(query, context) {
    if (!['default', 'desktop-linux'].includes(context)) throw new Error('Use PURGE_CONTEXT=default or desktop-linux.');
    const endpoint = query(context, 'context', 'inspect', context, '--format', '{{ (index .Endpoints "docker").Host }}');
    if (!/^(unix:\/\/\/|npipe:\/\/\/\/\.\/pipe\/)/.test(endpoint)) throw new Error(`Cleanup requires a local Docker socket. Found ${endpoint}.`);
    return context;
}

function cleanDevcontainer(host, { preview = false, win = windows, context = process.env.PURGE_CONTEXT || host.defaultEngine(win) } = {}) {
    const { directory, composeContainers, belongsToCheckout, docker, query } = host;
    cleanupEngine(query, context);
    const containers = inspectCleanupEngine(context, win, () => composeContainers(context));
    const belongsHere = c => belongsToCheckout(c);
    const projects = new Set(containers.filter(belongsHere).map(c => c.project));
    const workspaceImages = new Set();
    for (const project of projects) {
        const members = containers.filter(c => c.project === project);
        if (!members.every(belongsHere)) throw new Error(`Another checkout also uses Compose project ${project}. Cleanup stopped.`);
        for (const c of members) {
            if (c.service === 'workspace' && c.image.startsWith('vsc-')) workspaceImages.add(c.image);
        }
    }
    if (!projects.size) return console.log('No dev containers found for this checkout.');
    if (preview) {
        console.log(`Docker context ${context}. Compose projects selected for checkout cleanup:`);
        for (const project of projects) console.log(`  ${project}`);
        console.log('Cleanup removes their containers, networks, and local images, and retains volumes.');
        return;
    }
    for (const project of projects) {
        const files = ['-f', path.join(directory, 'docker-compose.yml')];
        docker(context, 'compose', '-p', project, ...files, 'down', '--remove-orphans', '--rmi', 'local');
    }
    for (const image of workspaceImages) {
        if (query(context, 'image', 'ls', '-q', image) && !query(context, 'ps', '-aq', '--filter', 'ancestor=' + image)) {
            docker(context, 'image', 'rm', image);
        }
    }
    console.log('Cleaned this checkout’s dev containers. Model volumes are available for the next build.');
}

function purgeContexts({ output, query, defaultEngine }, win, selected) {
    if (selected || win) return [cleanupEngine(query, selected || defaultEngine(win))];
    const registered = lines(output('docker', ['context', 'ls', '--format', '{{.Name}}']));
    const contexts = ['default'];
    if (registered.includes('desktop-linux')) contexts.push('desktop-linux');
    return contexts.map(context => cleanupEngine(query, context));
}

function engineAccessHelp(context, win, message, fullPurge) {
    if (/permission denied|access (?:is )?denied/i.test(message)) {
        return win
            ? 'Use a Windows host terminal under the account that started Docker Desktop.'
            : 'Check that your Ubuntu user has access to the selected Docker socket.';
    }
    if (win) {
        const start = 'Open Docker Desktop on Windows and wait for the engine to finish starting.';
        if (context === 'desktop-linux') {
            return `${start} If its menu offers 'Switch to Linux containers', select it.`;
        }
        return start;
    }
    if (context === 'desktop-linux') {
        const start = 'Start Docker Desktop on Ubuntu with `systemctl --user start docker-desktop`.';
        return fullPurge ? `${start} To clean only native Docker, rerun with PURGE_CONTEXT=default.` : start;
    }
    return 'If native Docker is stopped, start it with `sudo systemctl start docker`.';
}

function inspectCleanupEngine(context, win, inspect, { fullPurge = false } = {}) {
    try {
        return inspect();
    } catch (error) {
        throw new Error(`Cannot inspect ${context}.\n${error.message}\n${engineAccessHelp(context, win, error.message, fullPurge)}\n`
            + `Verify the connection with \`docker --context ${context} info\` before retrying cleanup.`);
    }
}

async function confirmCleanup(confirmation, input) {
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

function inspectModelDirectory(directory) {
    const stat = fs.lstatSync(directory, { throwIfNoEntry: false });
    if (!stat) return null;
    if (!stat.isDirectory() || fs.realpathSync(directory) !== directory) {
        throw new Error(`Expected a real model directory at ${directory}.`);
    }
    const mountTargets = lines(fs.readFileSync('/proc/self/mountinfo', 'utf8')).map(line =>
        line.split(' ')[4].replace(/\\([0-7]{3})/g, (_, octal) => String.fromCharCode(parseInt(octal, 8))));
    const nestedMount = mountTargets.find(target => target.startsWith(directory + path.sep));
    if (nestedMount) throw new Error(`Unmount ${nestedMount} before clearing ${directory}.`);
    return { directory, device: stat.dev, inode: stat.ino };
}

function archivedComfyModels() {
    return inspectModelDirectory(path.join(os.homedir(), 'Projects/comfyui-data/workspace/comfyui/models'));
}

function deleteModelDirectoryContents(expected) {
    if (JSON.stringify(inspectModelDirectory(expected.directory)) !== JSON.stringify(expected)) {
        throw new Error(`The model directory changed after confirmation: ${expected.directory}.`);
    }
    for (const entry of fs.readdirSync(expected.directory)) {
        fs.rmSync(path.join(expected.directory, entry), { recursive: true, force: true });
    }
    console.log(`Cleared ${expected.directory}.`);
}

function inspectLabModelVolumes(query) {
    const names = new Set(lines(query(nativeContext, 'volume', 'ls', '--format', '{{.Name}}')));
    return labModelVolumes.flatMap(({ project, key, subdirectory, shared }, index) => {
        const name = `${project}_${key}`;
        if (!names.has(name)) return [];
        const volume = JSON.parse(query(nativeContext, 'volume', 'inspect', '--format', '{{json .}}', name));
        const labels = volume.Labels ?? {};
        const composeOwned = labels['com.docker.compose.project'] === project && labels['com.docker.compose.volume'] === key;
        const sharedStore = shared && labels['io.ollama-lab.model-store'] === 'shared-ollama';
        if (volume.Name !== name || volume.Driver !== 'local' || Object.keys(volume.Options ?? {}).length
                || !(composeOwned || sharedStore)) {
            throw new Error(`Unexpected driver or Compose ownership for model volume ${name}.`);
        }
        const target = `/storage/model-${index}`;
        const active = query(nativeContext, 'ps', '--filter', `volume=${name}`, '--format', '{{.Names}}');
        return [{ name, target, subdirectory, created: volume.CreatedAt, active }];
    });
}

function clearDockerModelVolumes({ directory, docker, query }, volumes) {
    const compose = JSON.parse(query(nativeContext, 'compose', '-f', path.join(directory, 'docker-compose.yml'),
        'config', '--format', 'json'));
    const image = compose.services.sandbox.image;
    const mounts = volumes.flatMap(({ name, target }) => [
        '--mount', `type=volume,source=${name},target=${target},volume-nocopy`,
    ]);
    docker(nativeContext, 'run', '--rm', '--pull=never', '--network=none', '--read-only',
        '--user=0:0', '--cap-drop=ALL', '--cap-add=DAC_OVERRIDE', '--security-opt=no-new-privileges',
        ...mounts, '--entrypoint', '/bin/sh', image, '-ec', `
for directory do
    if [ -L "$directory" ] || { [ -e "$directory" ] && [ ! -d "$directory" ]; }; then
        printf 'Unexpected model directory: %s\n' "$directory" >&2
        exit 1
    fi
done
for directory do
    if [ -d "$directory" ]; then
        find "$directory" -mindepth 1 -maxdepth 1 -exec rm -rf -- {} +
    fi
done`, 'model-storage', ...volumes.map(({ target, subdirectory }) => target + subdirectory));
    for (const { name } of volumes) console.log(`Cleared models from ${name}.`);
}

async function cleanModelStorage(host, { preview = false, input = process.stdin } = {}) {
    if (process.platform !== 'linux') throw new Error('Run model-storage cleanup on the Ubuntu host.');
    const { query } = host;
    cleanupEngine(query, nativeContext);
    const engine = JSON.parse(query(nativeContext, 'info', '--format', '{{json .}}'));
    if (!engine.ID || engine.OSType !== 'linux' || /docker desktop/i.test(engine.OperatingSystem)) {
        throw new Error('Model-storage cleanup requires the native Linux Docker engine on context default.');
    }
    const volumes = inspectLabModelVolumes(query);
    const comfy = archivedComfyModels();
    if (!volumes.length && !comfy) return console.log('No lab model storage found.');
    console.log('Model storage selected for permanent deletion:');
    for (const { name, active } of volumes) {
        console.log(`  Docker volume ${name}${active ? ` (in use by ${lines(active).join(', ')})` : ''}`);
    }
    if (comfy) console.log(`  ${comfy.directory}`);
    if (preview) return;
    if (volumes.some(volume => volume.active)) throw new Error('Stop the listed model services before cleaning their storage.');

    await confirmCleanup('clean model storage', input);
    if (query(nativeContext, 'info', '--format', '{{.ID}}') !== engine.ID
            || JSON.stringify(inspectLabModelVolumes(query)) !== JSON.stringify(volumes)
            || JSON.stringify(archivedComfyModels()) !== JSON.stringify(comfy)) {
        throw new Error('Model storage changed after confirmation. Run the cleanup again to review it.');
    }
    if (volumes.length) clearDockerModelVolumes(host, volumes);
    if (comfy) deleteModelDirectoryContents(comfy);
}

function purgeEngine({ docker, query }, context, win) {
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

async function cleanDocker(host, { preview = false, input = process.stdin, win = windows, context: selected = process.env.PURGE_CONTEXT } = {}) {
    const { docker, query } = host;
    const contexts = purgeContexts(host, win, selected);
    const engines = new Map();
    for (const context of contexts) {
        const id = inspectCleanupEngine(context, win, () => query(context, 'info', '--format', '{{.ID}}'), { fullPurge: true });
        if (!id) throw new Error(`Docker returned an empty engine ID for ${context}.`);
        if (engines.has(id)) {
            console.log(`${context} shares the engine already listed for ${engines.get(id)}.`);
            continue;
        }
        engines.set(id, context);
        console.log(`Docker disk usage on ${context}`);
        docker(context, 'system', 'df');
    }
    console.log(`This stops every container and permanently deletes images, build cache, unused networks and local volumes for every project on ${contexts.join(' and ')}, including Ollama models and databases.`);
    if (preview) return;
    await confirmCleanup('purge ' + contexts.join(' '), input);
    const failures = [];
    for (const [id, context] of engines) {
        try {
            if (query(context, 'info', '--format', '{{.ID}}') !== id) throw new Error('The Docker engine changed after confirmation.');
            purgeEngine(host, context, win);
        } catch (error) {
            failures.push(`${context}: ${error.message}`);
        }
    }
    if (failures.length) throw new Error(failures.join('\n'));
}

module.exports = { cleanDocker, cleanDevcontainer, cleanModelStorage };
