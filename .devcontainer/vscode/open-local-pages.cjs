// Activates the VS Code extension and bridges workspace commands to the browser preview.
const net = require('node:net');
const vscode = require('vscode');
const { registerImagePaste } = require('./terminal-image-paste.cjs');

function activate(context) {
    registerImagePaste(vscode, context);
    startBrowserBridge(context, 'webui', 3000);
    startBrowserBridge(context, 'n8n', 5678);
    startBrowserBridge(context, 'cad-screen', 6080, '/vnc.html?autoconnect=true');
    startBrowserBridge(context, 'workspace-cad-screen', 6081, '/vnc.html?autoconnect=true');
    context.subscriptions.push(
        vscode.commands.registerCommand('ollamaLab.cadDesktop', () => {
            const terminal = vscode.window.createTerminal({ name: 'CAD Desktop', cwd: '/workspace' });
            terminal.show();
            terminal.sendText('make screen');
        }),
        vscode.commands.registerCommand('ollamaLab.cadExternal', async () => {
            const url = vscode.Uri.parse('http://127.0.0.1:6080/vnc.html?autoconnect=true');
            await vscode.env.openExternal(await vscode.env.asExternalUri(url));
        }),
    );
}

function startBrowserBridge(context, service, port, page = '') {
    // An abstract Unix socket is local to the container and disappears on exit.
    const endpoint = '\0ollama-lab-' + service + '-' + process.getuid();
    const server = net.createServer(async connection => {
        connection.on('error', console.error);
        try {
            const remote = vscode.Uri.parse('http://127.0.0.1:' + port + page);
            const url = (await vscode.env.asExternalUri(remote)).toString(true);
            connection.write(JSON.stringify({ url }) + '\n');
            const settings = vscode.workspace.getConfiguration('workbench.browser');
            const useRemote = settings.get('enableRemoteProxy') && settings.get('dataStorage') !== 'global';
            const browserUrl = useRemote ? remote.toString(true) : url;
            try {
                await vscode.commands.executeCommand('workbench.action.browser.open', {
                    url: browserUrl,
                    reuseUrlFilter: browserUrl,
                });
            } catch (error) {
                if (!service.endsWith('cad-screen') || !await vscode.env.openExternal(vscode.Uri.parse(url))) throw error;
            }
            connection.end(JSON.stringify({ opened: true }) + '\n');
        } catch (error) {
            connection.end(JSON.stringify({ error: error.message }) + '\n');
        }
    });
    server.on('error', console.error);
    server.listen(endpoint);
    context.subscriptions.push({ dispose: () => server.close() });
}

module.exports = { activate };
