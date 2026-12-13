const net = require('node:net');
const vscode = require('vscode');
const { registerImagePaste } = require('./terminal-image.cjs');

function activate(context) {
    registerImagePaste(vscode, context);
    // An abstract Unix socket is local to the container and disappears on exit.
    const endpoint = '\0ollama-lab-webui-' + process.getuid();
    const server = net.createServer(async connection => {
        connection.on('error', console.error);
        try {
            const remote = vscode.Uri.parse('http://127.0.0.1:3000');
            const url = (await vscode.env.asExternalUri(remote)).toString(true);
            connection.write(JSON.stringify({ url }) + '\n');
            const settings = vscode.workspace.getConfiguration('workbench.browser');
            const useRemote = settings.get('enableRemoteProxy') && settings.get('dataStorage') !== 'global';
            const browserUrl = useRemote ? remote.toString(true) : url;
            await vscode.commands.executeCommand('workbench.action.browser.open', {
                url: browserUrl,
                reuseUrlFilter: browserUrl,
            });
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
