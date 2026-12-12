const fs = require('node:fs');
const path = require('node:path');

const OLLAMA = 'http://ollama:11434';
const STATE = '/var/lib/ollama-lab-webui';
const VERSION = '0.14.0';
const VENV = STATE + '/venv-' + VERSION;

function tag(name) {
    if (typeof name !== 'string' || !name.trim()) throw Error('Expected an Ollama model name.');
    name = name.trim();
    return name.split('/').at(-1).includes(':') ? name : name + ':latest';
}

function inventory() {
    const file = path.join(__dirname, '../models.json');
    const config = JSON.parse(fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, ''));
    if (!Array.isArray(config.recommended) || !config.recommended.length ||
        !Array.isArray(config.models) || !config.models.length) {
        throw Error('models.json requires recommendations and model categories.');
    }
    const recommended = [...new Set(config.recommended.map(item => tag(item.model)))];
    const defaults = new Set(recommended);
    for (const group of config.models) {
        if (!group.name || !Array.isArray(group.models) || !group.models.includes(group.default)) {
            throw Error('Each category in models.json needs a name and a default in its model list.');
        }
        group.models = [...new Set(group.models.map(tag))];
        group.default = tag(group.default);
        defaults.add(group.default);
    }
    const context = new Map();
    for (const [model, value] of Object.entries(config.context ?? {})) {
        if (value == null) continue;
        if (!Number.isSafeInteger(value) || value <= 0) throw Error('Invalid context for ' + model);
        context.set(tag(model).toLowerCase(), value);
    }
    return { ...config, context, defaults: [...defaults], startup: recommended };
}

async function api(endpoint, body, base = OLLAMA) {
    const response = await fetch(base + '/api/' + endpoint, body && {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    });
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

module.exports = { OLLAMA, STATE, VERSION, VENV, tag, inventory, api, cappedContext };
