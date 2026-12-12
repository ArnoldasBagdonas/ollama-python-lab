const fs = require('node:fs');
const os = require('node:os');
const { execFileSync } = require('node:child_process');
const { STATE, VENV, VERSION, OLLAMA, inventory, api, cappedContext } = require('./models.cjs');

const run = (file, ...args) => execFileSync(file, args, { stdio: 'inherit' });

async function configureCline() {
    const directory = os.homedir() + '/.cline/data';
    const state = directory + '/globalState.json';
    if (fs.existsSync(state) || fs.existsSync(directory + '/settings/providers.json')) {
        console.log('Keeping existing Cline settings.');
        return;
    }
    const { startup, context } = inventory();
    const model = startup[0];
    let limit = context.get(model.toLowerCase());
    if (limit) {
        try {
            const show = await api('show', { model });
            limit = cappedContext(limit, show.model_info);
        } catch {
            console.log('Cannot inspect the recommended model yet. Using models.json for Cline setup.');
        }
    }
    const settings = {
        welcomeViewCompleted: true, ollamaBaseUrl: OLLAMA,
        ollamaApiOptionsCtxNum: limit && String(limit),
        planModeApiProvider: 'ollama', planModeOllamaModelId: model,
        actModeApiProvider: 'ollama', actModeOllamaModelId: model,
    };
    fs.mkdirSync(directory, { recursive: true });
    fs.writeFileSync(state, JSON.stringify(settings, null, 2), { flag: 'wx' });
    console.log('Cline Plan and Act use', model, 'at', OLLAMA);
}

function install() {
    if (fs.existsSync(VENV + '/.installed') && fs.existsSync(VENV + '/bin/open-webui')) {
        console.log('Reusing Open WebUI', VERSION);
        return;
    }
    console.log('Installing Open WebUI', VERSION);
    run('python', '-m', 'venv', '--without-pip', VENV);
    run('uv', 'pip', 'install', '--python', VENV + '/bin/python',
        '--torch-backend', 'cpu', 'open-webui==' + VERSION);
    fs.writeFileSync(VENV + '/.installed', '');
}

async function setup() {
    run('mountpoint', '-q', STATE);
    if (process.argv[2] === '--locked') return install();
    await configureCline();
    if (fs.statSync(STATE).uid !== process.getuid()) {
        run('sudo', '-n', 'chown', '-hR', process.getuid() + ':' + process.getgid(), STATE);
    }
    run('flock', STATE + '/install.lock', process.execPath, __filename, '--locked');
}

setup().catch(error => {
    console.error('Container setup failed.', error.message);
    process.exitCode = 1;
});
