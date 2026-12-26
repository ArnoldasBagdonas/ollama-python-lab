const fs = require('node:fs');
const path = require('node:path');

const OLLAMA = 'http://ollama:11434';
const STATE = '/var/lib/ollama-lab-webui';
const VERSION = '0.14.0';
const VENV = STATE + '/venv-' + VERSION;
const catalog = process.env.LAB_GPU_CATALOG || path.join(__dirname, '../model-config/models.gpu.json');

function npuInventory(file = path.join(path.dirname(catalog), 'models.npu.json')) {
    const config = readCatalog(file, flmTag, flmTag, true);
    const names = new Set(config.models.flatMap(group => group.models));
    const byTag = new Map([...names].map(name => [name, {
        tag: name,
        // Lemonade builds its model ID from the FastFlowLM checkpoint tag.
        id: name.replaceAll(':', '-') + '-FLM',
        context: config.context.get(name) ?? null,
        max_context: config.max_context[name],
    }]));
    if (config.startup.some(name => byTag.get(name)?.max_context == null)) {
        throw Error('NPU recommendations must be listed models with token context.');
    }
    return { ...config, byTag };
}

function flmTag(name) {
    if (typeof name !== 'string' || !/^[\w.-]+:[\w.-]+$/.test(name)) {
        throw Error('Expected an exact FastFlowLM model tag.');
    }
    return name;
}

function tag(name) {
    if (typeof name !== 'string' || !name.trim()) throw Error('Expected an Ollama model name.');
    name = name.trim();
    return name.split('/').at(-1).includes(':') ? name : name + ':latest';
}

function contextLengths(values, field, filename, modelKey, allowNullMax) {
    if (!values || typeof values !== 'object' || Array.isArray(values)) {
        throw Error(filename + ' requires a ' + field + ' object.');
    }
    const lengths = new Map();
    for (const [model, value] of Object.entries(values)) {
        if (field === 'context' && value === null) continue;
        if (!(allowNullMax && value === null) && (!Number.isSafeInteger(value) || value <= 0)) {
            throw Error(`${filename} ${field} for ${model} must be a positive integer.`);
        }
        const key = modelKey(model);
        if (lengths.has(key)) throw Error(`${filename} ${field} lists ${model} more than once.`);
        lengths.set(key, value);
    }
    return lengths;
}

function readCatalog(file, normalizeTag, modelKey, allowNullMax = false) {
    const filename = path.basename(file);
    const config = JSON.parse(fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, ''));
    if (!Array.isArray(config.recommended) || !config.recommended.length ||
        !Array.isArray(config.models) || !config.models.length) {
        throw Error(filename + ' requires recommendations and model categories.');
    }
    const recommended = [...new Set(config.recommended.map(item => normalizeTag(item.model)))];
    const defaults = new Set(recommended);
    for (const group of config.models) {
        if (!group.name || !Array.isArray(group.models) || !group.models.includes(group.default)) {
            throw Error('Each category in ' + filename + ' needs a name and a default in its model list.');
        }
        group.models = [...new Set(group.models.map(normalizeTag))];
        group.default = normalizeTag(group.default);
        defaults.add(group.default);
    }
    const context = contextLengths(config.context ?? {}, 'context', filename, modelKey, allowNullMax);
    const maxContext = contextLengths(config.max_context, 'max_context', filename, modelKey, allowNullMax);
    const listed = new Set([...recommended, ...config.models.flatMap(group => group.models),
        ...Object.keys(config.context ?? {})]);
    for (const model of listed) {
        const key = modelKey(model);
        const maximum = maxContext.get(key);
        if (maximum === undefined) throw Error(`${filename} is missing max_context for ${model}.`);
        const requested = context.get(key);
        if (requested !== undefined && maximum === null) {
            throw Error(`${filename} cannot set token context for ${model} without a token maximum.`);
        }
        if (requested !== undefined && requested > maximum) {
            throw Error(`${filename} context for ${model} (${requested}) exceeds max_context (${maximum}).`);
        }
    }
    return { ...config, context, defaults: [...defaults], startup: recommended };
}

function inventory() {
    return readCatalog(catalog, tag, name => tag(name).toLowerCase());
}

async function api(endpoint, body, base = OLLAMA) {
    const response = await fetch(base + '/api/' + endpoint, body && {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    });
    // Older Ollama versions return an empty response when a model copy succeeds.
    if (endpoint === 'copy' && response.ok) {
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

module.exports = { OLLAMA, STATE, VERSION, VENV, tag, inventory, npuInventory, api, cappedContext };
