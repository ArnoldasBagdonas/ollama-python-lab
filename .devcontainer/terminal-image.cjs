const fs = require('node:fs');
const path = require('node:path');
const { randomUUID } = require('node:crypto');

const extensions = new Map([['image/png', 'png'], ['image/jpeg', 'jpg'], ['image/webp', 'webp'], ['image/gif', 'gif']]);
const maxBytes = 32 * 1024 * 1024;

function registerImagePaste(vscode, context) {
    let staging;
    context.subscriptions.push({ dispose() {
        if (staging) fs.rmSync(staging, { recursive: true, force: true });
    } });
    const command = vscode.commands.registerCommand('ollamaLab.pasteTerminalImage', () => {
        const terminal = vscode.window.activeTerminal;
        if (!terminal) return vscode.window.showInformationMessage('Open the Qwen terminal prompt first.');
        const panel = vscode.window.createWebviewPanel('ollamaLab.imagePaste', 'Paste image into Qwen',
            vscode.ViewColumn.Active, { enableScripts: true, localResourceRoots: [] });
        const nonce = randomUUID();
        let saving = false;
        panel.webview.onDidReceiveMessage(async message => {
            if (saving) return;
            saving = true;
            try {
                if (!vscode.window.terminals.includes(terminal)) throw Error('The original terminal has closed.');
                const ext = extensions.get(message?.type);
                const bytes = message?.bytes;
                if (!ext || !(bytes instanceof ArrayBuffer) || !bytes.byteLength || bytes.byteLength > maxBytes) {
                    throw Error('Paste a PNG, JPEG, WebP or GIF image up to 32 MiB.');
                }
                staging ??= fs.mkdtempSync('/tmp/ollama-lab-paste-');
                const file = path.join(staging, randomUUID() + '.' + ext);
                await fs.promises.writeFile(file, Buffer.from(bytes), { mode: 0o600, flag: 'wx' });
                // Qwen promotes a bracketed paste containing an image path into an attachment.
                terminal.sendText('\x1b[200~' + file + '\x1b[201~', false);
                panel.dispose();
                terminal.show();
            } catch (error) {
                saving = false;
                vscode.window.showErrorMessage('Image paste failed. ' + error.message);
            }
        });
        panel.webview.html = `<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'nonce-${nonce}'">
<title>Paste image into Qwen</title></head><body>
<label for="paste">Paste your screenshot here (Ctrl+V or ⌘V).</label>
<textarea id="paste" autofocus rows="1"></textarea><p role="status" id="status"></p>
<script nonce="${nonce}">
const vscode = acquireVsCodeApi();
const status = document.getElementById('status');
document.getElementById('paste').focus();
document.addEventListener('paste', async event => {
    event.preventDefault();
    const file = Array.from(event.clipboardData.files).find(file => ${JSON.stringify([...extensions.keys()])}.includes(file.type));
    if (!file || file.size > ${maxBytes}) {
        status.textContent = 'Copy a PNG, JPEG, WebP or GIF image up to 32 MiB and paste again.';
        return;
    }
    try {
        vscode.postMessage({ type: file.type, bytes: await file.arrayBuffer() });
    } catch {
        status.textContent = 'The image could not be read. Copy it again and retry.';
    }
});
</script></body></html>`;
    });
    context.subscriptions.push(command);
}

module.exports = { registerImagePaste };
