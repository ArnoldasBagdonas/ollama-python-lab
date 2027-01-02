// The host launcher uses VS Code's Node runtime. These tests invoke a simulated Docker engine.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const cp = require('node:child_process');
const path = require('node:path');
const fs = require('node:fs');
const os = require('node:os');
const { Readable } = require('node:stream');
const host = require('../.devcontainer/host/devcontainer-cli.cjs');
const { cleanDevcontainer, cleanDocker, cleanModelStorage } = require('../.devcontainer/host/docker-cleanup.cjs');
const root = path.dirname(__dirname);

function fakeDocker(t, respond) {
    t.mock.method(cp, 'spawnSync', (command, args) => {
        assert.equal(command, 'docker');
        return { status: 0, stdout: respond(args) || '', stderr: '' };
    });
}

test('Windows CLI lookup follows the active VS Code launcher and supports the legacy layout', t => {
    const install = 'C:\\Program Files\\Microsoft VS Code';
    const runtime = path.win32.join(install, 'Code.exe');
    const launcher = path.win32.join(install, 'bin', 'code.cmd');
    const versioned = path.win32.join(install, 'c1c08d4bc3', 'resources', 'app', 'out', 'cli.js');
    const legacy = path.win32.join(install, 'resources', 'app', 'out', 'cli.js');
    const files = new Set([launcher, versioned, legacy]);
    t.mock.method(fs, 'existsSync', file => files.has(file));
    t.mock.method(fs, 'readFileSync', file => {
        assert.equal(file, launcher);
        return '"%~dp0..\\Code.exe" "%~dp0..\\c1c08d4bc3\\resources\\app\\out\\cli.js" %*';
    });
    assert.equal(host.windowsCodeCli(runtime), versioned);
    files.delete(launcher);
    assert.equal(host.windowsCodeCli(runtime), legacy);
});

test('Windows editor URIs retain drive and WSL checkout paths', () => {
    for (const folder of ['C:\\My Lab', '\\\\wsl.localhost\\Ubuntu\\home\\user\\lab']) {
        const config = path.win32.join(folder, '.devcontainer', 'windows-amd', 'devcontainer.json');
        const uri = host.editorUri(folder, config, 'desktop-linux', true);
        const match = /^vscode-remote:\/\/dev-container\+([0-9a-f]+)\/workspace$/.exec(uri);
        const info = JSON.parse(Buffer.from(match[1], 'hex').toString());
        assert.equal(info.hostPath, folder);
        assert.equal(info.settings.context, 'desktop-linux');
        assert.equal(info.configFile.authority, folder.startsWith('C:') ? '' : 'wsl.localhost');
        assert.ok(info.configFile.path.endsWith('/.devcontainer/windows-amd/devcontainer.json'));
    }
});

test('Windows automatic mode requires both an AMD adapter and WSL GPU forwarding', t => {
    let adapter = 'PCI\\VEN_1002&DEV_1586';
    let forwarding = 0;
    const calls = [];
    t.mock.method(cp, 'spawnSync', command => {
        calls.push(command);
        if (command === 'pnputil.exe') return { status: 0, stdout: adapter };
        assert.equal(command, 'wsl.exe');
        return { status: forwarding, stdout: '' };
    });
    assert.equal(host.selectMode('cpu', true), 'cpu');
    assert.deepEqual(calls, []);
    assert.equal(host.selectMode('auto', true), 'gpu');
    forwarding = 1;
    assert.equal(host.selectMode('auto', true), 'cpu');
    assert.throws(() => host.selectMode('gpu', true), /WSL 2 GPU device/);
    adapter = 'PCI\\VEN_10DE&DEV_2803';
    calls.length = 0;
    assert.equal(host.selectMode('auto', true), 'cpu');
    assert.deepEqual(calls, ['pnputil.exe']);
});

test('Ubuntu automatic mode requires an AMD render node and /dev/kfd', t => {
    let vendor = '0x1002';
    let kfd = true;
    t.mock.method(fs, 'existsSync', () => true);
    t.mock.method(fs, 'readdirSync', () => ['card0', 'renderD128']);
    t.mock.method(fs, 'statSync', file => ({ isCharacterDevice: () => file !== '/dev/kfd' || kfd }));
    t.mock.method(fs, 'readFileSync', () => vendor);
    assert.equal(host.selectMode('auto', false), 'gpu');
    kfd = false;
    assert.equal(host.selectMode('auto', false), 'cpu');
    assert.throws(() => host.selectMode('gpu', false), /AMD render node/);
    kfd = true;
    vendor = '0x8086';
    assert.equal(host.selectMode('auto', false), 'cpu');
});

test('Windows setup starts Docker Desktop and selects the Linux engine', t => {
    let running = false, engine = 'windows';
    const changes = [];
    fakeDocker(t, args => {
        switch (args.join(' ')) {
        case 'desktop status --format json': return JSON.stringify({ Status: running ? 'running' : 'stopped' });
        case 'desktop start': running = true; changes.push('start'); break;
        case '--context default info --format {{.OSType}}': return engine;
        case '--context default ps -q':
        case '--context desktop-linux compose version': break;
        case 'desktop engine use linux': engine = 'linux'; changes.push('linux'); break;
        case '--context desktop-linux info --format {{json .}}': return JSON.stringify({ OSType: engine, KernelVersion: 'microsoft-standard-WSL2' });
        default: assert.fail(args.join(' '));
        }
    });
    assert.equal(host.prepareEngine(true), 'desktop-linux');
    assert.equal(host.prepareEngine(true), 'desktop-linux');
    assert.deepEqual(changes, ['start', 'linux']);
});

test('scoped clean selects this checkout, keeps named volumes and never prunes the engine', t => {
    const directory = path.join(root, '.devcontainer');
    const operations = [];
    fakeDocker(t, args => {
        const cmd = args.slice(2);
        if (cmd[0] === 'context') return 'unix:///var/run/docker.sock';
        if (cmd.includes('--format')) return [
            ['local', directory, 'workspace', root, 'vsc-checkout'],
            ['local', directory, 'ollama', '', 'ollama/ollama:latest'],
            ['other', '/other/.devcontainer', 'workspace', '/other', 'vsc-other'],
        ].map(x => JSON.stringify(x)).join('\n');
        if (cmd[0] === 'compose') { operations.push(cmd); return; }
        if (cmd.join(' ') === 'image ls -q vsc-checkout') return 'image-id';
        if (cmd.join(' ') === 'ps -aq --filter ancestor=vsc-checkout') return '';
        if (cmd.join(' ') === 'image rm vsc-checkout') { operations.push(cmd); return; }
        assert.fail(cmd.join(' '));
    });
    const output = t.mock.method(console, 'log', () => {});
    cleanDevcontainer(host.dockerHost, { context: 'default', preview: true });
    assert.deepEqual(operations, []);
    assert.deepEqual(output.mock.calls.map(call => call.arguments[0]).filter(line => line.startsWith('  ')), ['  local']);
    cleanDevcontainer(host.dockerHost, { context: 'default' });
    assert.deepEqual(operations, [
        ['compose', '-p', 'local', '-f', path.join(directory, 'docker-compose.yml'), 'down', '--remove-orphans', '--rmi', 'local'],
        ['image', 'rm', 'vsc-checkout'],
    ]);
});

test('scoped clean refuses a Compose name shared with a different checkout', t => {
    fakeDocker(t, args => {
        if (args.includes('inspect')) return 'unix:///var/run/docker.sock';
        assert.ok(args.includes('--format'));
        return [
            ['collision', path.join(root, '.devcontainer'), 'ollama', '', 'ollama/ollama:latest'],
            ['collision', '/other/.devcontainer', 'workspace', '/other', 'vsc-other'],
        ].map(x => JSON.stringify(x)).join('\n');
    });
    assert.throws(() => cleanDevcontainer(host.dockerHost, { context: 'default' }), /Another checkout/);
});

test('scoped clean explains how to reconnect to Docker on Windows and Ubuntu', t => {
    const cases = [
        {
            win: true, context: 'desktop-linux', endpoint: 'npipe:////./pipe/dockerDesktopLinuxEngine',
            detail: 'The system cannot find the file specified.', guidance: /Switch to Linux containers/,
        },
        {
            win: false, context: 'default', endpoint: 'unix:///var/run/docker.sock',
            detail: 'Cannot connect to the Docker daemon.', guidance: /sudo systemctl start docker/,
        },
    ];
    for (const { win, context, endpoint, detail, guidance } of cases) {
        const mock = t.mock.method(cp, 'spawnSync', (command, args) => {
            assert.equal(command, 'docker');
            assert.deepEqual(args.slice(0, 2), ['--context', context]);
            if (args[2] === 'context') return { status: 0, stdout: endpoint };
            assert.equal(args[2], 'ps');
            return { status: 1, stderr: detail };
        });
        assert.throws(() => cleanDevcontainer(host.dockerHost, { win, context }), error => {
            assert.ok(error.message.includes(detail));
            assert.match(error.message, guidance);
            assert.ok(error.message.includes(`docker --context ${context} info`));
            return true;
        });
        assert.equal(mock.mock.callCount(), 2);
        mock.mock.restore();
    }
});

test('account recovery selects the right service in this checkout and only restarts n8n after success', t => {
    const directory = path.join(root, '.devcontainer');
    let resetStatus = 0;
    const operations = [];
    t.mock.method(console, 'log', () => {});
    t.mock.method(cp, 'spawnSync', (command, args) => {
        assert.equal(command, 'docker');
        assert.deepEqual(args.slice(0, 2), ['--context', 'default']);
        const cmd = args.slice(2);
        if (cmd[0] === 'ps') {
            return { status: 0, stdout: [
                ['current', directory, 'workspace', root, 'vsc-checkout', 'running'],
                ['current', directory, 'n8n', '', 'n8nio/n8n', 'running'],
                ['previous', directory, 'n8n', '', 'n8nio/n8n', 'exited'],
                ['other', '/other/.devcontainer', 'n8n', '', 'n8nio/n8n', 'running'],
            ].map(c => JSON.stringify(c)).join('\n') };
        }
        operations.push(cmd);
        return { status: cmd.includes('exec') ? resetStatus : 0 };
    });

    host.recoverAccount('open-webui', 'default');
    host.recoverAccount('n8n', 'default');
    resetStatus = 1;
    assert.throws(() => host.recoverAccount('n8n', 'default'), /failed/);
    assert.throws(() => host.recoverAccount('unknown', 'default'), /Use APP=/);
    const compose = ['compose', '-p', 'current', '-f', path.join(directory, 'docker-compose.yml')];
    const n8n = [...compose, 'exec', 'n8n', 'node', '/opt/ollama-lab-n8n/n8n-owner.cjs'];
    const webUI = [...compose, 'exec', 'workspace', 'node',
        '/opt/ollama-lab/.devcontainer/workspace/lab-commands.cjs', 'recover-open-webui'];
    assert.deepEqual(operations, [webUI, n8n, [...compose, 'restart', 'n8n'], n8n]);
});

function simulatePurge(t, { registered = ['default', 'desktop-linux', 'remote'],
    engineId = context => context, endpoint = context => 'unix:///run/' + context + '.sock' } = {}) {
    const calls = [];
    fakeDocker(t, args => {
        if (args.join(' ') === 'context ls --format {{.Name}}') return registered.join('\n');
        const [flag, context, ...command] = args;
        assert.equal(flag, '--context');
        assert.ok(registered.includes(context));
        if (command[0] === 'context') return endpoint(context);
        if (command.join(' ') === 'info --format {{.ID}}') return engineId(context);
        calls.push([context, command.join(' ')]);
        if (command.join(' ') === 'container ls --quiet') return context + '-container';
    });
    return calls;
}

const reply = answer => Readable.from([answer + '\n']);

test('model cleanup only mounts allowlisted volumes and clears the archive models', { skip: process.platform !== 'linux' }, async t => {
    const home = fs.mkdtempSync(path.join(os.tmpdir(), 'lab-model-clean-'));
    t.after(() => fs.rmSync(home, { recursive: true, force: true }));
    t.mock.method(os, 'homedir', () => home);
    const comfy = path.join(home, 'Projects/comfyui-data/workspace/comfyui');
    const archive = path.join(comfy, 'models');
    fs.mkdirSync(archive, { recursive: true });
    fs.writeFileSync(path.join(archive, 'model.bin'), 'example');
    fs.writeFileSync(path.join(comfy, 'workflow.json'), '{}');
    const name = 'ollama-python-lab-n8n-linux-amd_ollama-data';
    const mutations = [];
    let active = '';
    const dockerHost = {
        directory: '/test/.devcontainer',
        docker(context, ...args) {
            assert.equal(context, 'default');
            mutations.push(args);
        },
        query(context, ...args) {
            assert.equal(context, 'default');
            switch (args[0]) {
            case 'context': return 'unix:///var/run/docker.sock';
            case 'info': return args.at(-1) === '{{.ID}}' ? 'test-engine' : JSON.stringify({ ID: 'test-engine', OSType: 'linux' });
            case 'volume':
                if (args[1] === 'ls') return `${name}\nother-project_n8n-data`;
                assert.equal(args.at(-1), name);
                return JSON.stringify({ Name: name, Driver: 'local', Labels: { 'io.ollama-lab.model-store': 'shared-ollama' } });
            case 'ps': return active;
            case 'compose': return JSON.stringify({ services: { sandbox: { image: 'local-fixture' } } });
            default: assert.fail(args.join(' '));
            }
        },
    };

    await cleanModelStorage(dockerHost, { preview: true });
    active = 'ollama';
    await assert.rejects(cleanModelStorage(dockerHost), /Stop the listed model services/);
    active = '';
    await assert.rejects(cleanModelStorage(dockerHost, { input: reply('cancel') }), /Cleanup cancelled/);
    assert.deepEqual(mutations, []);
    assert.ok(fs.existsSync(path.join(archive, 'model.bin')));
    await cleanModelStorage(dockerHost, { input: reply('clean model storage') });
    assert.equal(mutations.length, 1);
    assert.equal(mutations[0][0], 'run');
    assert.deepEqual(mutations[0].filter(arg => arg.startsWith('type=volume')), [
        `type=volume,source=${name},target=/storage/model-0,volume-nocopy`,
    ]);
    assert.equal(mutations[0].at(-1), '/storage/model-0/models');
    assert.deepEqual(fs.readdirSync(archive), []);
    assert.ok(fs.existsSync(path.join(comfy, 'workflow.json')));
});

test('shared model volume is provisioned only when it is missing', t => {
    const volume = { external: true, name: 'ollama-python-lab-n8n-linux-amd_ollama-data' };
    const create = [];
    let volumes = '';
    fakeDocker(t, args => {
        assert.deepEqual(args.slice(0, 3), ['--context', 'default', 'volume']);
        if (args[3] === 'ls') return volumes;
        create.push(args.slice(3));
    });
    host.prepareModelVolume('default', volume);
    volumes = volume.name;
    host.prepareModelVolume('default', volume);
    assert.deepEqual(create, [[
        'create', '--driver', 'local', '--label', 'io.ollama-lab.model-store=shared-ollama', volume.name,
    ]]);
});

const expectedPurge = context => ['container ls --quiet', 'container stop ' + context + '-container',
    'system prune --all --force', 'volume prune --all --force', 'system df', 'container ls --all --quiet']
    .map(command => [context, command]);

test('Ubuntu previews both local engines and purges both after one confirmation', async t => {
    const calls = simulatePurge(t);
    await cleanDocker(host.dockerHost, { preview: true, input: reply('cancel'), win: false, context: '' });
    assert.deepEqual(calls.splice(0), [['default', 'system df'], ['desktop-linux', 'system df']]);
    await cleanDocker(host.dockerHost, { input: reply('purge default desktop-linux'), win: false, context: '' });
    assert.deepEqual(calls, [
        ['default', 'system df'], ['desktop-linux', 'system df'],
        ...expectedPurge('default'), ...expectedPurge('desktop-linux'),
    ]);
});

test('a single-engine answer cannot authorize a two-engine purge', async t => {
    const calls = simulatePurge(t);
    await assert.rejects(cleanDocker(host.dockerHost, { input: reply('purge default'), win: false, context: '' }), /cancelled/);
    assert.deepEqual(calls, [['default', 'system df'], ['desktop-linux', 'system df']]);
});

test('an unreachable registered Desktop stops cleanup before either engine is purged', async t => {
    const calls = simulatePurge(t, { engineId(context) {
        if (context === 'desktop-linux') throw new Error('socket unavailable');
        return context;
    } });
    await assert.rejects(cleanDocker(host.dockerHost, { input: reply('purge default desktop-linux'), win: false, context: '' }), error => {
        assert.match(error.message, /Cannot inspect desktop-linux/);
        assert.match(error.message, /socket unavailable/);
        assert.match(error.message, /systemctl --user start docker-desktop/);
        assert.match(error.message, /PURGE_CONTEXT=default/);
        return true;
    });
    assert.deepEqual(calls, [['default', 'system df']]);
});

test('Windows gives separate guidance for a missing or inaccessible Docker Desktop Linux pipe', async t => {
    let failure = 'The system cannot find the file specified.';
    const calls = simulatePurge(t, {
        registered: ['desktop-linux'],
        endpoint: () => 'npipe:////./pipe/dockerDesktopLinuxEngine',
        engineId() { throw new Error(failure); },
    });
    await assert.rejects(cleanDocker(host.dockerHost, { preview: true, win: true, context: '' }), error => {
        assert.match(error.message, /Cannot inspect desktop-linux/);
        assert.match(error.message, /The system cannot find the file specified/);
        assert.match(error.message, /Open Docker Desktop on Windows/);
        assert.match(error.message, /Switch to Linux containers/);
        assert.match(error.message, /docker --context desktop-linux info/);
        return true;
    });
    failure = 'permission denied while trying to connect to the docker API';
    await assert.rejects(cleanDocker(host.dockerHost, { preview: true, win: true, context: '' }), error => {
        assert.match(error.message, /permission denied/);
        assert.match(error.message, /Windows host terminal under the account that started Docker Desktop/);
        assert.match(error.message, /docker --context desktop-linux info/);
        return true;
    });
    assert.deepEqual(calls, []);
});

test('a remote endpoint in a registered local context prevents cleanup', async t => {
    const calls = simulatePurge(t, { endpoint: context => context === 'default' ? 'unix:///run/docker.sock' : 'ssh://other' });
    await assert.rejects(cleanDocker(host.dockerHost, { input: reply('purge default desktop-linux'), win: false, context: '' }), /local Docker socket/);
    assert.deepEqual(calls, []);
});

test('two contexts pointing to one daemon purge it once', async t => {
    const calls = simulatePurge(t, { engineId: () => 'shared' });
    await cleanDocker(host.dockerHost, { input: reply('purge default desktop-linux'), win: false, context: '' });
    assert.deepEqual(calls, [['default', 'system df'], ...expectedPurge('default')]);
});

test('a replaced engine is skipped and reported while the other confirmed engine is cleaned', async t => {
    let nativeChecks = 0;
    const calls = simulatePurge(t, { engineId: context => context === 'default' ? 'native-' + ++nativeChecks : context });
    await assert.rejects(cleanDocker(host.dockerHost, { input: reply('purge default desktop-linux'), win: false, context: '' }), /default: The Docker engine changed/);
    assert.deepEqual(calls, [['default', 'system df'], ['desktop-linux', 'system df'], ...expectedPurge('desktop-linux')]);
});
