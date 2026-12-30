/* Exercise the exact Code node shipped in the workflow export. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const workflow = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const files = path.join(__dirname, 'reference-packet');
const read = name => JSON.parse(fs.readFileSync(path.join(files, name + '.json'), 'utf8'));
const geometry = read('assembly-seed');
const manifest = read('crop-manifest');
const observations = read('observations');
const validationObservations = read('validation-observations');
const reviewedBy = 'Reference fixture inspection';
const input = {geometry, manifest, observations, validationObservations, reviewedBy};
const draft = Object.entries({
  'assembly-seed.json': geometry,
  'crop-manifest.json': manifest,
  'candidate-observations.json': observations,
}).map(([fileName,payload]) => ({json:{fileName,payload}}));
const node = workflow.nodes.find(row => row.name === 'Validate Fit Handoff');
const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;
const run = new AsyncFunction('$input', '$', node.parameters.jsCode);

async function check(review, archive={}, catalogAndPlan={}) {
  const context = {helpers:{getBinaryDataBuffer:async()=>Buffer.from(JSON.stringify(review))}};
  const current = {first:()=>review ? {binary:{data:{}}} : {}};
  const nodes = {
    'Archive Run': {first:()=>({json:{runId:'run-1',step2:'/tmp/run-1',...archive}})},
    'Build Candidate Packet': {all:()=>draft},
    'Validate Catalog and Seed': {first:()=>({json:catalogAndPlan})},
  };
  const result = await run.call(context, current, name=>nodes[name]);
  return JSON.parse(Buffer.from(result[0].binary.data.data,'base64').toString('utf8'));
}

(async()=>{
  const ready = await check(input);
  assert.equal(ready.status, 'ready');
  assert.deepEqual(ready.validationObservations, validationObservations);
  assert.deepEqual(ready.observations, observations);
  assert.equal((await check(null)).status,'awaiting-review');
  const stale = JSON.parse(JSON.stringify(input));
  stale.manifest.instances[0].cropId='old crop';
  assert.match((await check(stale)).reason,/does not match/);
  const reused = {...input, validationObservations:{items:[observations.items[0]]}};
  assert.match((await check(reused)).reason,/Invalid or repeated/);
  const outside = JSON.parse(JSON.stringify(input));
  outside.validationObservations.items[0].pixels=[[0,0]];
  assert.match((await check(outside)).reason,/outside the crop/);
  const excluded = await check({...input, excludedCropIds:[manifest.instances[0].cropId]});
  assert.match(excluded.reason,/At least two pose-anchor occurrences/);
  const unknown = await check({...input, excludedCropIds:['unreviewed.png']});
  assert.match(unknown.reason,/unknown or duplicate excluded crop/);
  const degenerate=structuredClone(input);
  for (const [i,row] of degenerate.observations.items.filter(item=>item.instance===manifest.instances[0].id &&
    manifest.anchorFeatures.includes(item.feature)).entries()) {
    const {x,y}=manifest.instances[0].cropRectangle;
    row.pixels=[[x+i,y+i]];
  }
  assert.match((await check(degenerate)).reason,/Missing four checked pose-anchor points/);
  const changed=await check(null,{sourceReview:{schemaVersion:1,targetSha256:'old',photos:{}},
                                  files:[{name:'shared-geometry.md',sha256:'changed'}]});
  assert.match(changed.reason,/different target description/);
  if (process.argv[3]) fs.writeFileSync(process.argv[3],JSON.stringify(ready,null,2)+'\n');
  console.log('PASS reviewed packet, missing review, stale manifest, reused landmark, out-of-crop measurement, collinear anchor, and changed target');
})().catch(error=>{console.error(error);process.exit(1)});
