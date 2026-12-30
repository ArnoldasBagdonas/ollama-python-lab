const { createRequire } = require('node:module');
const { createInterface } = require('node:readline/promises');
const { Writable } = require('node:stream');

async function newPassword() {
    if (!process.stdin.isTTY) throw Error('Run the password reset from an interactive host terminal.');
    const silent = new Writable({ write(_chunk, _encoding, done) { done(); } });
    const input = createInterface({ input: process.stdin, output: silent, terminal: true });
    const controller = new AbortController();
    input.once('close', () => controller.abort());
    input.once('SIGINT', () => controller.abort());
    const ask = async prompt => {
        process.stdout.write(prompt);
        const answer = await input.question('', { signal: controller.signal });
        process.stdout.write('\n');
        return answer;
    };
    try {
        const password = await ask('New n8n owner password: ');
        if (password !== await ask('Confirm new password: ')) throw Error('The passwords did not match.');
        return password;
    } finally {
        input.close();
    }
}

async function resetPassword() {
    const password = await newPassword();
    // Load the owner provisioning service from the lab's pinned n8n image.
    const install = '/usr/local/lib/node_modules/n8n';
    process.env.APP_ROOT_PATH = install;
    const n8nRequire = createRequire(install + '/package.json');
    n8nRequire('reflect-metadata');
    const { Container } = n8nRequire('@n8n/di');
    const { DbConnection, GLOBAL_OWNER_ROLE, UserRepository } = n8nRequire('@n8n/db');
    const { OwnerSetupRequestDto } = n8nRequire('@n8n/api-types');
    const { OwnershipService } = n8nRequire('./dist/services/ownership.service.js');
    const db = Container.get(DbConnection);
    await db.init();
    try {
        const owner = await Container.get(UserRepository).findOne({
            select: ['id', 'email', 'firstName', 'lastName'],
            where: { role: { slug: GLOBAL_OWNER_ROLE.slug } },
        });
        if (!owner?.email) throw Error('Complete the local n8n owner setup in the editor first.');
        const payload = { email: owner.email, firstName: owner.firstName, lastName: owner.lastName, password };
        const validation = OwnerSetupRequestDto.safeParse(payload);
        if (!validation.success) throw Error(validation.error.issues[0].message);
        await Container.get(OwnershipService).setupOwner(payload, { overwriteExisting: true });
    } finally {
        await db.close();
    }
}

resetPassword().catch(error => {
    console.error(error.name === 'AbortError' ? '\nPassword reset cancelled.' : error.message);
    process.exitCode = 1;
});
