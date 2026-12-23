// Run via npm after building. Install only the actual tarball, without the
// source tree, dev dependencies, network access or lifecycle scripts.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { existsSync, mkdtempSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';

const root = mkdtempSync(join(tmpdir(), 'neomundi-package-'));
const npm = (cwd, ...args) =>
  execFileSync(process.execPath, [process.env.npm_execpath, ...args, '--ignore-scripts', '--offline'],
    { cwd, encoding: 'utf8' });
const originalFetch = globalThis.fetch;
try {
  const [packed] = JSON.parse(npm(process.cwd(), 'pack', '--json', '--pack-destination', root));
  writeFileSync(join(root, 'package.json'), '{"private":true}');
  npm(root, 'install', '--no-audit', '--no-fund', '--legacy-peer-deps', './' + packed.filename);

  // n8n provides this peer. Link only this module into the disposable host.
  symlinkSync(resolve('node_modules/n8n-workflow'), join(root, 'node_modules/n8n-workflow'),
    process.platform === 'win32' ? 'junction' : 'dir');
  const local = createRequire(join(root, 'package.json'));
  const manifest = local(packed.name + '/package.json');
  const dir = dirname(local.resolve(packed.name + '/package.json'));
  const api = local(packed.name);
  const [nodePath] = manifest.n8n.nodes;
  const [credentialPath] = manifest.n8n.credentials;
  assert.equal(local(join(dir, nodePath)).NeoMundi, api.NeoMundi);
  assert.equal(local(join(dir, credentialPath)).NeoMundiApi, api.NeoMundiApi);
  const node = new api.NeoMundi();
  const credential = new api.NeoMundiApi();
  assert.equal(node.description.credentials[0].name, credential.name);
  assert.equal(node.description.credentials[0].required, false);
  assert.equal(credential.properties.find(p => p.name === 'apiKey').typeOptions.password, true);
  assert.deepEqual(credential.test.request, {
    baseURL: '={{$credentials.baseUrl}}',
    method: 'GET',
    url: '/v1/govern/esi-config',
  });
  assert.deepEqual(credential.authenticate.properties.headers, {
    'X-API-Key': '={{$credentials.apiKey}}',
  });
  assert.match(node.description.icon, /^file:/);
  const icon = join(dirname(nodePath), node.description.icon.slice(5));
  for (const file of [icon, manifest.types, 'LICENSE', 'NOTICE', 'LIMITATIONS.md']) {
    assert.ok(existsSync(join(dir, file)), 'Missing from package: ' + file);
  }

  const requests = [];
  const reads = [];
  const dummyKey = 'fake-neomundi-offline-test-key';
  globalThis.fetch = async (url, init) => {
    requests.push({ url, init });
    return new Response('{"request_id":"offline-fixture"}', { status: 200 });
  };
  async function measure(json, submit, saved = true) {
    const params = { operation: 'measure', mode: 'auto', latencyMs: 125, submit };
    const [[item]] = await node.execute.call({
      getInputData: () => [{ json }],
      getNodeParameter: (key, _index, fallback) => params[key] ?? fallback,
      continueOnFail: () => false,
      getCredentials: async (name) => {
        if (!saved) throw new Error('missing credential');
        reads.push(name);
        return { apiKey: dummyKey, baseUrl: 'https://test.invalid' };
      },
    });
    return item.json;
  }

  const usage = { usage: { prompt_tokens: 10, completion_tokens: 7, total_tokens: 17 } };
  assert.equal((await measure(usage, false)).status, 'not_submitted_local_only');
  assert.equal((await measure({ output: 'agent reply' }, true)).status, 'not_submitted_no_token_count');
  assert.equal((await measure({ tokenUsageEstimate: { totalTokens: 17 } }, true)).status,
    'not_submitted_unverified_token_count');
  await assert.rejects(measure(usage, true, false), /NeoMundi API credential/);
  assert.deepEqual(reads, []);
  assert.deepEqual(requests, []);

  const result = await measure(usage, true);
  assert.equal(result.requestId, 'offline-fixture');
  assert.equal(result.tokenCount, 17);
  assert.deepEqual(reads, [credential.name]);
  assert.equal(requests.length, 1);
  const [{ url, init }] = requests;
  assert.equal(url, 'https://test.invalid/v1/govern');
  assert.equal(init.headers['X-API-Key'], dummyKey);
  assert.equal(JSON.stringify([result, init.body]).includes(dummyKey), false);
  console.log(packed.name + '@' + packed.version + ' installed and exercised offline');
} finally {
  globalThis.fetch = originalFetch;
  rmSync(root, { recursive: true, force: true });
}
