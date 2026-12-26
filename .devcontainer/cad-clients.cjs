const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { randomUUID } = require('node:crypto');

const name = 'lab-cad';
const command = '/usr/local/bin/python';
const args = ['/opt/ollama-lab/.devcontainer/cad/server.py'];
const stdio = { command, args };

function configureCadProfiles(openCode, qwen, goose) {
    const mcp = openCode.mcp ??= {};
    delete mcp[name];
    (mcp.servers ??= {})[name] = {
        type: 'local', command: [command, ...args], codemode: false,
        timeout: { startup: 10000, execution: 240000 },
    };
    (qwen.mcpServers ??= {})[name] = { ...stdio, timeout: 240000 };
    (goose.extensions ??= {})[name] = {
        name, enabled: true, type: 'stdio', cmd: command, args, timeout: 240,
        description: 'Workspace KiCad, FreeCAD, CAD desktop and NPU vision',
    };
}

function configureClineCad() {
    const home = os.homedir();
    const settings = new Set([
        process.env.CLINE_MCP_SETTINGS_PATH || path.join(home, '.cline/data/settings/cline_mcp_settings.json'),
        path.join(process.env.VSCODE_AGENT_FOLDER || path.join(home, '.vscode-server'),
            'data/User/globalStorage/saoudrizwan.claude-dev/settings/cline_mcp_settings.json'),
    ]);
    for (const file of settings) {
        const config = fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, 'utf8')) : {};
        (config.mcpServers ??= {})[name] ??= { ...stdio, disabled: false, autoApprove: [], timeout: 240 };
        fs.mkdirSync(path.dirname(file), { recursive: true });
        const temporary = file + '.' + randomUUID();
        try {
            fs.writeFileSync(temporary, JSON.stringify(config, null, 2) + '\n', { mode: 0o600, flag: 'wx' });
            fs.renameSync(temporary, file);
        } finally {
            fs.rmSync(temporary, { force: true });
        }
    }
}

module.exports = { configureCadProfiles, configureClineCad };
