// Applies the connector's OWN decision code (from the installed tarball, not a
// re-implementation) to the records n8n 2.50.5 wrote for a Chat Model sub-node.
// Reason: n8n#26302 -- a sub-node's usage never reaches the main item, so the
// node cannot see it inside the workflow. Opens no socket.
// Usage: node classify_subnode.mjs <execution_raw.json> <n8n-nodes-neomundi dir>
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { join, resolve } from 'node:path';
const [, , execPath, pkgDir] = process.argv;
const require = createRequire(import.meta.url);
const { decide } = require(join(resolve(pkgDir), 'dist/core/decide.js'));
const raw = readFileSync(execPath, 'utf8');
const exec = JSON.parse(raw.slice(raw.indexOf('{')));
const runData = exec.data.resultData.runData;
const out = [];
for (const [name, runs] of Object.entries(runData)) {
  runs.forEach((run, i) => {
    for (const [conn, branches] of Object.entries(run.data ?? {})) {
      if (conn !== 'ai_languageModel') continue;
      for (const item of branches.flat()) {
        const d = decide({ json: item.json, latencyMs: run.executionTime, mode: 'auto', submit: false });
        out.push({
          node: name, run: i, n8nFieldsPresent: Object.keys(item.json),
          executionTimeMs: run.executionTime,
          decision: d.ok ? { ok: true, tokenSource: d.tokenSource, tokenCount: d.tokenCount, usagePath: d.usagePath }
                         : { ok: false, status: d.outcome.status, reason: d.outcome.reason },
        });
      }
    }
  });
}
console.log(JSON.stringify({ classifier: 'n8n-nodes-neomundi dist/core/decide.js', results: out }, null, 2));
