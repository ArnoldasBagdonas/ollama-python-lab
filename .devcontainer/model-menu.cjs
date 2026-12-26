const readline = require('node:readline');
const { tag } = require('./models.cjs');

function printInventory(config, installed, loaded, available) {
    const names = new Map();
    function row(name, marked, description = config.model_descriptions?.[name]) {
        const status = loaded.has(name) ? 'loaded'
            : installed.has(name) ? 'installed'
            : available && !available.has(name) ? 'unsupported' : 'missing';
        names.set(name, status);
        console.log(' ', marked ? '*' : ' ', status.padEnd(11), name + (description ? '  ' + description : ''));
    }
    console.log('\nOpen WebUI inventory (* = category default)');
    for (const group of config.models) {
        console.log('\n' + group.name);
        if (group.description) console.log('  ' + group.description);
        for (const name of group.models) row(name, name === group.default);
    }
    console.log('\nRecommended models');
    for (const item of config.recommended) row(tag(item.model), true, item.description);
    const statuses = [...names.values()];
    const unsupported = statuses.filter(status => status === 'unsupported').length;
    const missing = statuses.filter(status => status === 'missing').length;
    console.log('\n%d models available, %d installed, %d missing%s.',
        names.size - unsupported, names.size - unsupported - missing, missing,
        unsupported ? ', ' + unsupported + ' unsupported' : '');
}

async function ask(prompt) {
    const input = readline.createInterface({ input: process.stdin, output: process.stdout });
    try {
        process.stdout.write(prompt);
        for await (const line of input) return line.trim();
        return '';
    } finally {
        input.close();
    }
}

function downloads(answer, config, installed, { resolveTag = tag, available } = {}) {
    const chosen = new Set();
    for (const token of answer.split(',').map(value => value.trim()).filter(Boolean)) {
        const names = /^r$/i.test(token) ? config.startup : /^d$/i.test(token) ? config.defaults : [resolveTag(token)];
        for (const name of names) {
            if (!installed.has(name) && (!available || available.has(name))) chosen.add(name);
        }
    }
    return [...chosen];
}

async function choose(config, installed, requested, options) {
    if (!process.stdin.isTTY) return [];
    if (requested) {
        if (installed.has(requested)) return [];
        const answer = await ask('Install ' + requested + '? Type y or press Enter to skip: ');
        return /^y(es)?$/i.test(answer) ? [requested] : [];
    }
    console.log('\nInstall models?\n');
    console.log('  r   Recommended models    (%d missing)', downloads('r', config, installed, options).length);
    console.log('  d   All defaults          (%d missing)', downloads('d', config, installed, options).length);
    console.log('\nEnter shortcuts or model names separated by commas.');
    console.log('Press Enter to skip downloads.');
    return downloads(await ask('> '), config, installed, options);
}

module.exports = { printInventory, downloads, choose };
