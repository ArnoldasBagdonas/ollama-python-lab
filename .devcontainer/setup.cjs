const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { randomBytes } = require('node:crypto');
const { execFileSync, spawnSync } = require('node:child_process');
const { configureClineCad } = require('./cad-clients.cjs');
const { seedCadProfiles } = require('./run.cjs');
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
            console.log('Cannot inspect the recommended model yet. Using models.gpu.json for Cline setup.');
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

function writePhotoAnnotationSchema() {
    const directory = '/workspace/n8n/image-to-freecad';
    if (!fs.existsSync(directory)) return;

    const output = execFileSync('/opt/views3d/bin/python', ['-c', [
        'import json',
        'from views3d.schema import PhotoAnnotation',
        'print(json.dumps(PhotoAnnotation.model_json_schema(), indent=2))',
    ].join('\n')]);
    const schemaPath = path.join(directory, 'photo-annotation.schema.json');
    if (fs.existsSync(schemaPath) && fs.readFileSync(schemaPath).equals(output)) return;

    const temporary = schemaPath + '.' + randomBytes(8).toString('hex');
    try {
        fs.writeFileSync(temporary, output, { flag: 'wx' });
        fs.renameSync(temporary, schemaPath);
    } finally {
        fs.rmSync(temporary, { force: true });
    }
}

async function setup() {
    run('mountpoint', '-q', STATE);
    if (process.argv[2] === '--locked') {
        writePhotoAnnotationSchema();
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
        install();
        seedCadProfiles();
        for (const key of [process.env.LAB_SANDBOX_KEY, process.env.LAB_VIEWS3D_KEY].filter(Boolean)) {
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
        return;
    }
    await configureCline();
    configureClineCad();
    if (fs.statSync(STATE).uid !== process.getuid()) {
        run('sudo', '-n', 'chown', '-hR', process.getuid() + ':' + process.getgid(), STATE);
    }
    run('flock', STATE + '/install.lock', process.execPath, __filename, '--locked');
}

setup().catch(error => {
    console.error('Container setup failed.', error.message);
    process.exitCode = 1;
});
