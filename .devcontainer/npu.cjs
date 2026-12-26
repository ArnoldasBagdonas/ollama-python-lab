const { setTimeout: sleep } = require('node:timers/promises');
const { stripVTControlCharacters } = require('node:util');
const { transferProgress } = require('./download-progress.cjs');
const { npuInventory } = require('./models.cjs');
const { choose, printInventory } = require('./model-menu.cjs');

const selectInstalled = (config, installed, requested) =>
    (requested ? [requested] : config.startup).find(name => installed.has(name));

function lemonade(base, endpoint, body, timeout = 10000) {
    return fetch(base + endpoint, {
        ...(body !== undefined ? { method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body) } : {}),
        signal: AbortSignal.timeout(timeout),
    }).then(async response => {
        const data = await response.json();
        if (!response.ok || data.error) {
            const error = data.error?.message || data.error || response.statusText;
            throw Error(`Lemonade ${endpoint}: ${error}`);
        }
        return data;
    });
}

function watchFastFlowLogs(base, model) {
    const url = new URL('/logs/stream', base);
    url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:';
    const socket = new WebSocket(url);
    let lastProgress = 0;
    let activeModel;
    const ready = new Promise(resolve => {
        socket.addEventListener('open', () => socket.send(JSON.stringify({ type: 'logs.subscribe' })), { once: true });
        socket.addEventListener('message', event => {
            let message;
            try { message = JSON.parse(event.data); } catch { return; }
            if (message.type === 'logs.snapshot') resolve();
            if (message.type !== 'logs.entry' || message.entry?.tag !== 'FLM') return;
            const native = stripVTControlCharacters(message.entry.line || '').replace(/^.*?\(FLM\)\s*/, '');
            const checkpoint = native.match(/^\[FLM\]\s+Model:\s+(\S+)/);
            if (checkpoint) activeModel = checkpoint[1];
            const progress = /^\[FLM\]\s+(?:Downloading\b|Download (?:completed|failed)\b|Overall progress\b|All (?:downloads|files)\b|Model (?:downloaded|already downloaded)\b|Retrying\b)/i;
            const failure = /^(?:\[ERROR\]\s|Failed to (?:open partial file|download)\b)/i;
            if (activeModel !== model || (!progress.test(native) && !failure.test(native))) return;
            lastProgress = Date.now();
            console.log(native);
        });
        socket.addEventListener('error', resolve, { once: true });
        socket.addEventListener('close', resolve, { once: true });
    });
    return {
        ready: Promise.race([ready, sleep(1000, undefined, { ref: false })]),
        reporting: () => socket.readyState === WebSocket.OPEN && Date.now() - lastProgress < 6000,
        close: () => socket.close(),
    };
}

async function download(base, endpoint, body, name) {
    // Let Lemonade own the job so the terminal can reconnect and show progress.
    const logs = endpoint === '/pull' ? watchFastFlowLogs(base, name) : undefined;
    try {
        await logs?.ready;
        let job = await lemonade(base, endpoint, { ...body, stream: true, subscribe: false });
        const id = job.id;
        if (!id) throw Error(`Lemonade did not start a download for ${name}.`);
        let previous;
        while (job.status === 'downloading') {
            const progress = transferProgress(job.bytes_downloaded, job.bytes_total) ||
                (Number.isFinite(job.percent) ? `${Math.round(job.percent)}%` : '');
            const status = job.file
                ? `${job.file} (${job.file_index}/${job.total_files}) ${progress}`.trimEnd()
                : 'Waiting for file information…';
            if (status !== previous && !logs?.reporting()) {
                console.log(`Lemonade: ${name}  ${status}`);
                previous = status;
            }
            await sleep(2000);
            job = (await lemonade(base, '/downloads')).find(item => item.id === id);
            if (!job) throw Error(`Lemonade no longer lists the download for ${name}. Run make npu again to check the model store.`);
        }
        if (job.status !== 'completed') throw Error(`Lemonade: ${name} download ${job.status}. ${job.error || ''}`.trim());
        console.log(`Lemonade: ${name} download complete.`);
    } finally {
        logs?.close();
    }
}

async function runNpu() {
    const base = process.env.LAB_NPU_URL;
    if (!base) throw Error('This devcontainer profile has no NPU. Open it with make devcontainer on a Linux system that exposes a supported AMD XDNA2 device.');
    const config = npuInventory();
    const ids = new Map([...config.byTag].map(([name, entry]) => [entry.id, name]));
    const resolveTag = name => {
        const resolved = ids.get(name) || name;
        if (!config.byTag.has(resolved)) throw Error('Unknown NPU model ' + name + '. See models.npu.json.');
        return resolved;
    };
    const name = process.env.WEBUI_MODEL?.trim();
    const requested = name && resolveTag(name);
    const tagsFor = modelIds => new Set(modelIds.map(id => ids.get(id)).filter(Boolean));
    const models = async (all = false) => tagsFor(
        (await lemonade(base, all ? '/models?show_all=true' : '/models')).data.map(item => item.id),
    );
    let available;
    for (let tries = 0; tries < 12; tries++) {
        try {
            available = await models(true);
            break;
        } catch (error) {
            if (tries === 11) throw Error('The devcontainer’s Lemonade service is unavailable. Reopen or rebuild the devcontainer in VS Code to restart its services.', { cause: error });
            await sleep(500);
        }
    }
    if (!available.size) {
        console.log('Preparing Lemonade FastFlowLM backend…');
        await download(base, '/install', { recipe: 'flm', backend: 'npu' }, 'FastFlowLM');
        for (let tries = 0; tries < 12; tries++) {
            available = await models(true);
            if (available.size) break;
            await sleep(500);
        }
    }
    const [installed, before] = await Promise.all([models(), lemonade(base, '/health')]);
    printInventory(config, installed, tagsFor((before.all_models_loaded || []).map(model => model.model_name)), available);
    if (requested && !available.has(requested) && !installed.has(requested)) {
        console.warn(`${requested} is absent from the FastFlowLM catalog for this build/device.`);
        return;
    }
    const picked = await choose(config, installed, requested, {
        available,
        resolveTag: name => {
            const resolved = resolveTag(name);
            if (!available.has(resolved) && !installed.has(resolved)) {
                throw Error(resolved + ' is absent from the FastFlowLM catalog for this build/device.');
            }
            return resolved;
        },
    });
    for (const name of picked) {
        console.log('Lemonade: downloading', name);
        await download(base, '/pull', { model_name: config.byTag.get(name).id, do_not_upgrade: true }, name);
        installed.add(name);
    }
    if (picked.length) console.log('Refresh an existing Open WebUI tab to see new downloads.');
    for (const [name, entry] of config.byTag) {
        if (installed.has(name) && entry.context != null) {
            await lemonade(base, '/models/' + encodeURIComponent(entry.id) + '/options', { ctx_size: entry.context });
        }
    }
    const selected = config.byTag.get(selectInstalled(config, installed, requested));
    if (!selected) {
        console.log('Lemonade is running. No NPU model loaded by this command.');
        return;
    }
    const options = selected.context == null ? {} : { ctx_size: selected.context, save_options: true };
    await lemonade(base, '/load', { model_name: selected.id, ...options }, 300000);
    const health = await lemonade(base, '/health');
    const active = health.all_models_loaded?.find(entry => entry.model_name === selected.id);
    console.log(`Loaded ${selected.tag} on ${active?.device || 'FastFlowLM'}` +
        (active?.recipe_options?.ctx_size ? ` with ${active.recipe_options.ctx_size} tokens` : '') + '.');
}

module.exports = { runNpu, selectInstalled, download };
