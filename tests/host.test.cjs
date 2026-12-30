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

test('only the Linux AMD profile with an XDNA2 device starts the NPU service', t => {
    let node = false;
    let pciDevice = '0x17f0';
    const stat = t.mock.method(fs, 'statSync', file => {
        assert.equal(file, '/dev/accel/accel0');
        return node ? { isCharacterDevice: () => true } : undefined;
    });
    t.mock.method(fs, 'readFileSync', file => {
        assert.equal(file, '/sys/class/accel/accel0/device/device');
        return pciDevice;
    });
    assert.equal(host.profileDirectory('cpu', false), '');
    assert.equal(host.profileDirectory('gpu', true), 'windows-amd');
    assert.equal(stat.mock.callCount(), 0);
    assert.equal(host.profileDirectory('gpu', false), 'linux-amd');
    node = true;
    assert.equal(host.profileDirectory('gpu', false), 'linux-amd-npu');
    pciDevice = '0x1502';
    assert.equal(host.profileDirectory('gpu', false), 'linux-amd');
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

test('scoped clean includes the active NPU overlay and keeps its named volumes', t => {
    const directory = path.join(root, '.devcontainer');
    const operations = [];
    fakeDocker(t, args => {
        const cmd = args.slice(2);
        if (cmd[0] === 'context') return 'unix:///var/run/docker.sock';
        if (cmd[0] === 'ps') return JSON.stringify(
            ['local', directory, 'lemonade', '', 'ollama-lab-lemonade:latest', 'running'],
        );
        if (cmd[0] === 'compose') { operations.push(cmd); return; }
        assert.fail(cmd.join(' '));
    });
    host.cleanDevcontainer();
    assert.deepEqual(operations, [[
        'compose', '-p', 'local',
        '-f', path.join(directory, 'docker-compose.yml'),
        '-f', path.join(directory, 'linux-amd', 'docker-compose.yml'),
        '-f', path.join(directory, 'linux-amd-npu', 'docker-compose.yml'),
        'down', '--rmi', 'local',
    ]]);
});

test('password recovery targets this checkout and restarts only after a successful reset', t => {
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

    host.resetN8nPassword('default');
    resetStatus = 1;
    assert.throws(() => host.resetN8nPassword('default'), /failed/);
    const compose = ['compose', '-p', 'current', '-f', path.join(directory, 'docker-compose.yml')];
    const reset = [...compose, 'exec', 'n8n', 'node', '/opt/ollama-lab-n8n/reset-password.cjs'];
    assert.deepEqual(operations, [reset, [...compose, 'restart', 'n8n'], reset]);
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
const expectedPurge = context => ['container ls --quiet', 'container stop ' + context + '-container',
    'system prune --all --force', 'volume prune --all --force', 'system df', 'container ls --all --quiet']
    .map(command => [context, command]);

test('Ubuntu previews both local engines and purges both after one confirmation', async t => {
    const calls = simulatePurge(t);
    await host.cleanDocker(reply('purge default desktop-linux'), false, '');
    assert.deepEqual(calls, [
        ['default', 'system df'], ['desktop-linux', 'system df'],
        ...expectedPurge('default'), ...expectedPurge('desktop-linux'),
    ]);
});

test('a single-engine answer cannot authorize a two-engine purge', async t => {
    const calls = simulatePurge(t);
    await assert.rejects(host.cleanDocker(reply('purge default'), false, ''), /cancelled/);
    assert.deepEqual(calls, [['default', 'system df'], ['desktop-linux', 'system df']]);
});

test('an unreachable registered Desktop stops cleanup before either engine is purged', async t => {
    const calls = simulatePurge(t, { engineId(context) {
        if (context === 'desktop-linux') throw new Error('socket unavailable');
        return context;
    } });
    await assert.rejects(host.cleanDocker(reply('purge default desktop-linux'), false, ''), /Cannot inspect desktop-linux/);
    assert.deepEqual(calls, [['default', 'system df']]);
});

test('a remote endpoint in a registered local context prevents cleanup', async t => {
    const calls = simulatePurge(t, { endpoint: context => context === 'default' ? 'unix:///run/docker.sock' : 'ssh://other' });
    await assert.rejects(host.cleanDocker(reply('purge default desktop-linux'), false, ''), /local Docker socket/);
    assert.deepEqual(calls, []);
});

test('two contexts pointing to one daemon purge it once', async t => {
    const calls = simulatePurge(t, { engineId: () => 'shared' });
    await host.cleanDocker(reply('purge default desktop-linux'), false, '');
    assert.deepEqual(calls, [['default', 'system df'], ...expectedPurge('default')]);
});

test('a replaced engine is skipped and reported while the other confirmed engine is cleaned', async t => {
    let nativeChecks = 0;
    const calls = simulatePurge(t, { engineId: context => context === 'default' ? 'native-' + ++nativeChecks : context });
    await assert.rejects(host.cleanDocker(reply('purge default desktop-linux'), false, ''), /default: The Docker engine changed/);
    assert.deepEqual(calls, [['default', 'system df'], ['desktop-linux', 'system df'], ...expectedPurge('desktop-linux')]);
});

for (const [label, registered, win, selected, target] of [
    ['native-only Ubuntu', ['default'], false, '', 'default'],
    ['Windows and WSL', ['default', 'desktop-linux'], true, '', 'desktop-linux'],
    ['explicit native context', ['default', 'desktop-linux'], false, 'default', 'default'],
    ['explicit Desktop context', ['default', 'desktop-linux'], false, 'desktop-linux', 'desktop-linux'],
]) {
    test(label + ' previews and purges one engine', async t => {
        const calls = simulatePurge(t, { registered });
        await host.cleanDocker(reply('purge ' + target), win, selected);
        assert.deepEqual(calls, [[target, 'system df'], ...expectedPurge(target)]);
    });
}
