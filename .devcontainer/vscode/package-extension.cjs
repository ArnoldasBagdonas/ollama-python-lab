const fs = require('node:fs');
const path = require('node:path');
const output = path.resolve(process.argv[2] || '/opt/webui-browser.vsix');
const { execFileSync } = require('node:child_process');

const manifest = {
    publisher: 'ollama-python-lab', name: 'webui-browser', version: '0.5.0',
    displayName: 'Ollama Lab WebUI Browser', engines: { vscode: '^1.109.0' },
    extensionKind: ['workspace'], activationEvents: ['onStartupFinished'],
    main: './open-local-pages.cjs',
    contributes: {
        commands: [
            { command: 'ollamaLab.pasteTerminalImage', title: 'Ollama Lab: Paste Image into Qwen Terminal' },
            { command: 'ollamaLab.cadDesktop', title: 'Ollama Lab: Start or Open CAD Desktop' },
            { command: 'ollamaLab.cadExternal', title: 'Ollama Lab: Open CAD Desktop in External Browser' },
        ],
        keybindings: [{ command: 'ollamaLab.pasteTerminalImage', key: 'ctrl+k ctrl+v', when: 'terminalFocus' }],
    },
};

process.chdir(__dirname);
fs.mkdirSync('extension');
fs.copyFileSync('open-local-pages.cjs', 'extension/open-local-pages.cjs');
fs.copyFileSync('terminal-image-paste.cjs', 'extension/terminal-image-paste.cjs');
fs.writeFileSync('extension/package.json', JSON.stringify(manifest));
fs.writeFileSync('[Content_Types].xml', `<?xml version="1.0"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="vsixmanifest" ContentType="text/xml"/>
  <Default Extension="json" ContentType="application/json"/>
  <Default Extension="cjs" ContentType="application/javascript"/>
</Types>`);
fs.writeFileSync('extension.vsixmanifest', `<?xml version="1.0"?>
<PackageManifest Version="2.0.0" xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011">
  <Metadata>
    <Identity Language="en-US" Id="${manifest.name}" Version="${manifest.version}" Publisher="${manifest.publisher}"/>
    <DisplayName>${manifest.displayName}</DisplayName>
  </Metadata>
  <Installation><InstallationTarget Id="Microsoft.VisualStudio.Code"/></Installation>
  <Assets><Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json" Addressable="true"/></Assets>
</PackageManifest>`);
execFileSync('zip', ['-qr', output, 'extension', '[Content_Types].xml', 'extension.vsixmanifest']);
