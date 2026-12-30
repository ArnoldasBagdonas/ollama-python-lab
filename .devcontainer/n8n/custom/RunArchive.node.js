const fs = require('node:fs/promises');
const path = require('node:path');
const os = require('node:os');
const {createHash} = require('node:crypto');
const {DatabaseSync} = require('node:sqlite');

const root = '/workspace/n8n/image-to-freecad';
const inputNames = /^(?:input.*\.(?:png|jpe?g)|shared-geometry\.md|reviewed-source-landmarks\.json)$/i;
const digest = data => createHash('sha256').update(data).digest('hex');
const json = data => JSON.stringify(data, null, 2) + '\n';

function executedWorkflow(executionId, workflowId) {
    const userFolder = process.env.N8N_USER_FOLDER || os.homedir();
    const db = new DatabaseSync(path.join(userFolder, '.n8n', 'database.sqlite'), {readOnly: true});
    try {
        const row = db.prepare(`
            SELECT d.workflowData, d.workflowVersionId
            FROM execution_data d JOIN execution_entity e ON e.id = d.executionId
            WHERE d.executionId = ? AND e.workflowId = ?
        `).get(executionId, workflowId);
        if (!row?.workflowData) throw new Error('The saved n8n execution graph is unavailable');
        return {...JSON.parse(row.workflowData), versionId: row.workflowVersionId};
    } finally {
        db.close();
    }
}

async function archivedInput(metadata) {
    const name = 'reviewed-source-landmarks.json';
    const entry = metadata.files.find(file => file.name === name);
    if (!entry) return metadata;
    try {
        const content = await fs.readFile(path.join(metadata.inputs, name));
        if (digest(content) !== entry.sha256) throw new Error('Review snapshot changed');
        return {...metadata, sourceReview: JSON.parse(content)};
    } catch (error) {
        return {...metadata, sourceReviewError: error.message};
    }
}

class RunArchive {
    description = {
        displayName: 'Archive Reconstruction Run',
        name: 'runArchive',
        group: ['transform'],
        version: 1,
        description: 'Freeze source inputs and the executed graph for this reconstruction run',
        defaults: {name: 'Archive Run'},
        inputs: ['main'],
        outputs: ['main'],
        properties: [],
    };

    async execute() {
        const executionId = this.getExecutionId();
        const workflowId = this.getWorkflow().id;
        if (!/^\d+$/.test(executionId)) throw new Error('Expected a saved n8n execution ID');
        const runId = `run-${executionId}`;
        const step1 = path.join(root, 'step1', runId);
        const step2 = path.join(root, 'step2', runId);
        const inputs = path.join(step1, 'inputs');
        const record = path.join(step1, 'inputs.json');
        const workflow = executedWorkflow(executionId, workflowId);
        const workflowSnapshot = json(workflow);

        await fs.mkdir(inputs, {recursive: true});
        await fs.mkdir(step2, {recursive: true});
        try {
            const existing = JSON.parse(await fs.readFile(record, 'utf8'));
            if (existing.workflowId !== workflowId || existing.workflowSha256 !== digest(workflowSnapshot)) {
                throw new Error('An existing run archive belongs to a different workflow snapshot');
            }
            return [[{json: await archivedInput(existing)}]];
        } catch (error) {
            if (error.code !== 'ENOENT') throw error;
        }
        await fs.writeFile(path.join(step2, 'workflow.json'), workflowSnapshot);
        await fs.writeFile(path.join(step2, 'fit-handoff.json'), json({
            status: 'awaiting-review', runId, reason: 'The current run has not produced a reviewed packet.',
        }));
        const source = path.join(root, 'inputs');
        const entries = (await fs.readdir(source, {withFileTypes: true}))
            .filter(entry => entry.isFile() && inputNames.test(entry.name))
            .sort((a, b) => a.name.localeCompare(b.name));
        const files = [];
        for (const {name} of entries) {
            const data = await fs.readFile(path.join(source, name));
            await fs.writeFile(path.join(inputs, name), data);
            files.push({name, size: data.length, sha256: digest(data)});
        }
        const metadata = {runId, workflowId, executionId, workflowSha256: digest(workflowSnapshot),
            step1, step2, inputs, files};
        await fs.writeFile(record, json(metadata));
        return [[{json: await archivedInput(metadata)}]];
    }
}

module.exports = {RunArchive};
