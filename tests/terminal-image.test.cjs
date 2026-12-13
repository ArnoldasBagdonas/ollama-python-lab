const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { registerImagePaste } = require('../.devcontainer/terminal-image.cjs');

test('image paste sends only a generated file path to the original terminal and leaves the prompt unsubmitted', async t => {
    let openPanel, paste, sent;
    const errors = [];
    const terminal = { sendText: (...args) => { sent = args; }, show() {} };
    const panel = { webview: { onDidReceiveMessage: fn => { paste = fn; } }, dispose() {} };
    const vscode = {
        commands: { registerCommand: (_, fn) => { openPanel = fn; return { dispose() {} }; } },
        window: { activeTerminal: terminal, terminals: [terminal], createWebviewPanel: () => panel,
            showErrorMessage: message => errors.push(message) },
        ViewColumn: { Active: 1 },
    };
    const context = { subscriptions: [] };
    registerImagePaste(vscode, context);
    t.after(() => context.subscriptions.forEach(subscription => subscription.dispose()));
    openPanel();
    vscode.window.activeTerminal = undefined;
    const bytes = Uint8Array.of(137, 80, 78, 71).buffer;
    await paste({ type: 'text/plain', bytes });
    assert.equal(sent, undefined);
    assert.equal(errors.length, 1);
    await paste({ type: 'image/png', bytes });
    const [text, submit] = sent;
    const match = /^\x1b\[200~(\/tmp\/ollama-lab-paste-[\w-]+\/[\w-]+\.png)\x1b\[201~$/.exec(text);
    assert.ok(match);
    assert.equal(submit, false);
    assert.deepEqual(fs.readFileSync(match[1]), Buffer.from(bytes));
});
