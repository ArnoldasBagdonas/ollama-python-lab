const fs = require('node:fs');
const path = require('node:path');
const readline = require('node:readline');
const { Readable } = require('node:stream');

const OLLAMA = 'http://ollama:11434';
const catalog = process.env.LAB_OLLAMA_CATALOG || path.join(__dirname, '../../model-config/models.ollama.json');

function tag(name) {
    if (typeof name !== 'string' || !name.trim()) throw Error('Expected an Ollama model name.');
    name = name.trim();
    return name.split('/').at(-1).includes(':') ? name : name + ':latest';
}

function contextLengths(values, field, filename, modelKey) {
    if (!values || typeof values !== 'object' || Array.isArray(values)) {
        throw Error(filename + ' requires a ' + field + ' object.');
    }
    const lengths = new Map();
    for (const [model, value] of Object.entries(values)) {
        const useDefault = field === 'context' && value === null;
        if (!useDefault && (!Number.isSafeInteger(value) || value <= 0)) {
            throw Error(`${filename} ${field} for ${model} must be a positive integer.`);
        }
        const key = modelKey(model);
        if (lengths.has(key)) throw Error(`${filename} ${field} lists ${model} more than once.`);
        lengths.set(key, value);
    }
    return lengths;
}

function readCatalog(file, normalizeTag, modelKey) {
    const filename = path.basename(file);
    const config = JSON.parse(fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, ''));
    if (!Array.isArray(config.recommended) || !config.recommended.length ||
        !Array.isArray(config.models) || !config.models.length) {
        throw Error(filename + ' requires recommendations and model categories.');
    }
    const recommended = [...new Set(config.recommended.map(item => normalizeTag(item.model)))];
    for (const group of config.models) {
        if (!group.name || !Array.isArray(group.models) || !group.models.includes(group.default)) {
            throw Error('Each category in ' + filename + ' needs a name and a default in its model list.');
        }
        group.models = [...new Set(group.models.map(normalizeTag))];
        group.default = normalizeTag(group.default);
    }
    const context = contextLengths(config.context ?? {}, 'context', filename, modelKey);
    const maxContext = contextLengths(config.max_context, 'max_context', filename, modelKey);
    const listed = new Set([...recommended, ...config.models.flatMap(group => group.models),
        ...Object.keys(config.context ?? {})]);
    for (const model of listed) {
        const key = modelKey(model);
        const maximum = maxContext.get(key);
        if (maximum === undefined) throw Error(`${filename} is missing max_context for ${model}.`);
        const requested = context.get(key);
        if (requested !== undefined && requested > maximum) {
            throw Error(`${filename} context for ${model} (${requested}) exceeds max_context (${maximum}).`);
        }
    }
    return { ...config, context, startup: recommended };
}

function inventory() {
    return readCatalog(catalog, tag, name => tag(name).toLowerCase());
}

async function api(endpoint, body, base = OLLAMA) {
    const response = await fetch(base + '/api/' + endpoint, body && {
        method: endpoint === 'delete' ? 'DELETE' : 'POST',
        headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    });
    // Copy and delete can succeed with an empty response.
    if (['copy', 'delete'].includes(endpoint) && response.ok) {
        await response.body?.cancel();
        return;
    }
    const data = await response.json();
    if (!response.ok || data.error) {
        throw Object.assign(Error(data.error || response.statusText), { status: response.status });
    }
    return data;
}

function cappedContext(configured, info = {}) {
    const native = info[info['general.architecture'] + '.context_length'] ??
        info.context_length ?? info.max_position_embeddings;
    return Number.isSafeInteger(native) && native > 0 ? Math.min(configured, native) : configured;
}

async function showModelCatalog(config = inventory(), requested = process.env.LAB_MODEL?.trim()) {
    const [tags, sessions] = await Promise.all([api('tags'), api('ps')]);
    const installed = new Set(tags.models.map(model => tag(model.model || model.name)));
    const loaded = new Set(sessions.models.map(model => tag(model.model || model.name)));
    const recommendations = new Set(config.startup);
    const models = new Set([...recommendations, ...config.models.flatMap(group => group.models), ...installed]);
    const requestedTag = requested && tag(requested);
    if (requestedTag) models.add(requestedTag);
    console.log('Installed Ollama models:', [...installed].sort().join(', ') || 'none');
    console.log('\nOllama model catalog (* = recommended, n.a. = not installed)');
    for (const name of models) {
        const status = installed.has(name) ? (loaded.has(name) ? 'installed (loaded)' : 'installed') : 'n.a.';
        const description = config.model_descriptions?.[name];
        console.log(' ', recommendations.has(name) ? '*' : ' ', status.padEnd(18), name + (description ? '  ' + description : ''));
    }
    const missing = requestedTag && !installed.has(requestedTag) ? requestedTag
        : [...models].find(name => !installed.has(name));
    if (missing) console.log(`\nTo install a model marked n.a., run make ollama ACTION=install MODEL=<tag>.\nExample: make ollama ACTION=install MODEL=${missing}`);
    return installed;
}

function transferProgress(completed, total) {
    if (!Number.isFinite(completed) || !Number.isFinite(total) || total <= 0) return '';
    const percent = Math.floor(Math.min(1, completed / total) * 100);
    const units = ['B', 'KiB', 'MiB', 'GiB'];
    const index = Math.min(units.length - 1, Math.max(0, Math.floor(Math.log2(total) / 10)));
    const unit = 1024 ** index;
    const digits = [0, 1, 1, 2][index];
    return `${percent}% (${(completed / unit).toFixed(digits)} / ${(total / unit).toFixed(digits)} ${units[index]})`;
}

async function pull(model) {
    console.log('Ollama: downloading', model);
    const response = await fetch(OLLAMA + '/api/pull', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ model, stream: true }),
    });
    const lines = readline.createInterface({ input: Readable.fromWeb(response.body) });
    let status;
    let previous;
    let lastPrinted = 0;
    for await (const line of lines) {
        if (!line.trim()) continue;
        const { status: state, completed, total, error } = JSON.parse(line);
        if (error || !response.ok) throw Object.assign(Error(error || response.statusText), { status: response.status });
        const progress = transferProgress(completed, total);
        const text = progress ? state + '  ' + progress : state;
        const now = Date.now();
        if (text !== previous && (state !== status || (progress && completed === total) || now - lastPrinted >= 1000)) {
            console.log('Ollama:', text);
            previous = text;
            lastPrinted = now;
        }
        status = state;
    }
    if (status !== 'success') throw Error('Incomplete download for ' + model);
}

async function ollamaModelAction(action, requested = process.env.LAB_MODEL?.trim()) {
    if (action === 'list') return showModelCatalog(undefined, requested);
    if (!['install', 'warm', 'release'].includes(action)) {
        throw Error('Use ACTION=list, install, warm or release for make ollama.');
    }
    if (!requested) throw Error(`Set MODEL to an exact Ollama tag for ACTION=${action}.`);
    const model = tag(requested);
    if (action === 'install') return pull(model);
    if (action === 'release') {
        const sessions = await api('ps');
        if (!sessions.models.some(session => tag(session.model || session.name) === model)) {
            return console.log('Ollama: model is already unloaded:', model);
        }
        await api('generate', { model, prompt: '', stream: false, keep_alive: 0 });
        return console.log('Ollama: released', model);
    }
    await api('generate', { model, prompt: '', stream: false });
    console.log('Ollama: warmed', model);
}

module.exports = { OLLAMA, tag, inventory, api, cappedContext, showModelCatalog, ollamaModelAction };
