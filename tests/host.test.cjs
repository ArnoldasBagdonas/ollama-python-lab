// The host launcher uses VS Code's Node runtime. These tests invoke a simulated Docker engine.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const cp = require('node:child_process');
const path = require('node:path');
const fs = require('node:fs');
const { Readable } = require('node:stream');
const host = require('../.devcontainer/host.cjs');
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

test('Ubuntu undo checks for workloads before stopping the service it started', t => {
    t.mock.method(cp, 'spawnSync', (command, args) => {
        if (command === 'systemctl') return { status: 0 };
        assert.equal(command, 'docker');
        assert.deepEqual(args, ['--context', 'default', 'ps', '-q']);
        return { status: 0, stdout: 'running' };
    });
    assert.throws(() => host.undo({ started_units: ['docker.service'] }, false), /workloads/);
});

test('Windows setup and undo restore a stopped Desktop, the previous engine and context', t => {
    let running = false, engine = 'windows', context = 'previous';
    fakeDocker(t, args => {
        switch (args.join(' ')) {
        case 'desktop status --format json': return JSON.stringify({ Status: running ? 'running' : 'stopped' });
        case 'desktop start': running = true; break;
        case 'desktop stop': running = false; break;
        case 'context show': return context;
        case '--context default info --format {{.OSType}}': return engine;
        case '--context default ps -q': case '--context desktop-linux ps -q':
        case '--context desktop-linux compose version': break;
        case 'desktop engine use linux': engine = 'linux'; context = 'desktop-linux'; break;
        case 'desktop engine use windows': engine = 'windows'; context = 'default'; break;
        case 'context use previous': context = 'previous'; break;
        case '--context desktop-linux info --format {{json .}}': return JSON.stringify({ OSType: engine, KernelVersion: 'microsoft-standard-WSL2' });
        default: assert.fail(args.join(' '));
        }
    });
    let saves = 0;
    const state = {};
    assert.equal(host.prepareEngine(state, true, () => saves++), 'desktop-linux');
    host.prepareEngine(state, true, () => saves++);
    assert.equal(saves, 2);
    t.mock.method(fs, 'rmSync', () => {});
    host.undo(state, true);
    assert.deepEqual([running, engine, context], [false, 'windows', 'previous']);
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
    host.cleanDevcontainer();
    assert.deepEqual(operations, [
        ['compose', '-p', 'local', '-f', path.join(directory, 'docker-compose.yml'), 'down', '--rmi', 'local'],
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
    assert.throws(() => host.cleanDevcontainer(), /Another checkout/);
});

for (const confirmed of [false, true]) {
    test('engine purge with confirmation ' + confirmed, async t => {
        const ops = [];
        const context = process.env.PURGE_CONTEXT || (process.platform === 'win32' ? 'desktop-linux' : 'default');
        const input = Readable.from([confirmed ? 'purge ' + context + '\n' : 'cancel\n']);
        fakeDocker(t, args => {
            const cmd = args.slice(2).join(' ');
            if (cmd.startsWith('context inspect')) return 'unix:///var/run/docker.sock';
            ops.push(cmd);
            return cmd === 'container ls --quiet' ? 'running' : '';
        });
        if (confirmed) {
            await host.cleanDocker(input);
            assert.deepEqual(ops, ['system df', 'container ls --quiet', 'container stop running', 'system prune --all --force', 'volume prune --all --force', 'system df', 'container ls --all --quiet']);
        } else {
            await assert.rejects(host.cleanDocker(input), /cancelled/);
            assert.deepEqual(ops, ['system df']);
        }
    });
}
