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

function executionSeconds(value, field, minimum) {
    if (!Number.isSafeInteger(value) || value < minimum || value > 7200) {
        throw Error(`${field} must be an integer between ${minimum} and 7200 seconds.`);
    }
    return value;
}

function modelSettings(config, filename, modelKey) {
    const defaults = Object.hasOwn(config, 'execution_defaults') ? config.execution_defaults : {};
    if (!defaults || typeof defaults !== 'object' || Array.isArray(defaults)) {
        throw Error(`${filename} execution_defaults must be an object.`);
    }
    const base = { request_timeout_seconds: 300, run_timeout_seconds: 3600, ...defaults };
    const executionDefaults = {
        request_timeout_seconds: executionSeconds(base.request_timeout_seconds, 'request_timeout_seconds', 1),
        run_timeout_seconds: executionSeconds(base.run_timeout_seconds, 'run_timeout_seconds', 10),
    };
    if (!Object.hasOwn(config, 'model_settings')) {
        return { contextTable: config.context ?? {}, maximumTable: config.max_context, executionDefaults, execution: new Map() };
    }
    if (!config.model_settings || typeof config.model_settings !== 'object' || Array.isArray(config.model_settings)) {
        throw Error(`${filename} model_settings must be an object.`);
    }
    if (Object.hasOwn(config, 'context') || Object.hasOwn(config, 'max_context')) {
        throw Error(`${filename} cannot mix model_settings and legacy context tables.`);
    }
    const contextTable = Object.create(null);
    const maximumTable = Object.create(null);
    const execution = new Map();
    for (const [name, settings] of Object.entries(config.model_settings)) {
        if (!settings || typeof settings !== 'object' || Array.isArray(settings)) {
            throw Error(`${filename} model_settings for ${name} must be an object.`);
        }
        const key = modelKey(name);
        if (execution.has(key)) throw Error(`${filename} model_settings lists ${name} more than once.`);
        contextTable[name] = settings.context ?? null;
        maximumTable[name] = settings.max_context;
        const budgets = { ...executionDefaults, ...settings };
        execution.set(key, {
            request_timeout_seconds: executionSeconds(budgets.request_timeout_seconds, `${name} request_timeout_seconds`, 1),
            run_timeout_seconds: executionSeconds(budgets.run_timeout_seconds, `${name} run_timeout_seconds`, 10),
        });
    }
    return { contextTable, maximumTable, executionDefaults, execution };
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
    const { contextTable, maximumTable, executionDefaults, execution } = modelSettings(config, filename, modelKey);
    const context = contextLengths(contextTable, 'context', filename, modelKey, allowNullMax);
    const maxContext = contextLengths(maximumTable, 'max_context', filename, modelKey, allowNullMax);
    const listed = new Set([...recommended, ...config.models.flatMap(group => group.models), ...Object.keys(contextTable)]);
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
    return { ...config, context, max_context: maximumTable, executionDefaults, execution,
        defaults: [...defaults], startup: recommended };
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
