// Runs OpenCode web searches with the DDGS package already in the devcontainer.
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';

const run = promisify(execFile);
const search = `
import json
import sys
from ddgs import DDGS

with DDGS(timeout=12) as ddgs:
    results = ddgs.text(sys.argv[1], max_results=5, safesearch="moderate")
print(json.dumps(results))
`;

export default {
    id: 'ollama-lab-web-search',
    async setup(ctx) {
        const registration = await ctx.websearch.transform(editor => {
            editor.add({
                id: 'lab-ddgs',
                name: 'Lab DDGS',
                async execute({ query }, { signal }) {
                    const { stdout } = await run('/opt/open-webui/bin/python', ['-c', search, query], {
                        signal, timeout: 20_000, maxBuffer: 256 * 1024,
                    });
                    return JSON.parse(stdout).map(result => ({
                        url: result.href,
                        title: result.title || result.href,
                        content: result.body || '',
                        time: {},
                    }));
                },
            });
        });
        return () => registration.dispose();
    },
};
