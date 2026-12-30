/* Exercise prompt expressions with a different target and verify its propagation. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const workflow = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const sentinel = 'SCOPE-SENTINEL: inspect the cobalt calibration fixture';
const occurrence = { fileName: 'fixture.png', imageWidth: 120, imageHeight: 100 };
const crop = { fileName: occurrence.fileName, x: 10, y: 8, width: 90, height: 75, cropId:'fixture__model.png',
  modelImage: { path:'step1/fixture__model.png', width:1229, height:1024 } };
const encoded = { cropBase64: 'image-sample' };
const reply = {message:{content: JSON.stringify({parts:[{label:'part proposal',definition:'observed surface',
  bounds:[10,20,900,930],visibility:'visible',planar:true}]})}};
const results = {
  'Decode Prompt': { first: () => ({json: {sharedGeometry: sentinel}}) },
  'Read Photo Dimensions': { all: () => [{json: occurrence}] },
  'Encode Step1 Crops': { itemMatching: () => ({json:encoded}) },
  'Prepare Crop Items': { itemMatching: () => ({json:crop}) },
};
const $ = name => results[name];
const forbidden = /\b(wooden|armchairs?|backrests?|seat(?:s|plate)?|armrests?|gussets?|chairs?)\b/i;
const inventory = workflow.nodes.find(node => node.name==='Prepare Part Inventory');
const requestItem = vm.runInNewContext(`(function(){${inventory.parameters.jsCode}})()`, {
  $, $input: { all: () => [{json:reply}] },
})[0].json;
assert.equal(JSON.parse(requestItem.request.messages[1].content).targetReference, sentinel);
const fixtures = {
  'Locate Shared Geometry': {sharedGeometry:sentinel,imageBase64:'image-sample'},
  'Annotate Crop Inventory': encoded,
  'Propose Initial Assembly': requestItem,
  'Measure Landmark Candidates': {cropBase64:'image-sample',label:'part proposal',
    approximateBounds:[10,20,900,930],landmarkFaces:[{position:'top_face',landmarks:[{id:'p1'}]}]},
  'Review Landmark Candidates': {cropBase64:'image-sample',label:'part proposal',
    approximateBounds:[10,20,900,930],landmarkFaces:[{position:'top_face',landmarks:[{id:'p1'}]}],retryCount:1,
    initialEstimate:{points:[{feature:'p1',xy:[743,915]}]}},
};
const prompts = workflow.nodes.filter(node => node.type==='n8n-nodes-base.httpRequest');
assert.deepEqual(prompts.map(node=>node.name).sort(),Object.keys(fixtures).sort());
for (const node of prompts) {
  const body=node.parameters.jsonBody;
  assert.match(body,/^=\{\{[\s\S]*\}\}$/);
  assert.doesNotMatch(body,forbidden,node.name);
  const expression=body.slice(3,-2).trim();
  assert.doesNotMatch(expression,/\}\}/,`${node.name} contains an early n8n expression terminator`);
  const evaluated=vm.runInNewContext(expression,{$,$json:fixtures[node.name]});
  const request=typeof evaluated==='string'?JSON.parse(evaluated):evaluated;
  assert.deepEqual([...request.messages[1].images],['image-sample'],node.name);
  const texts=request.messages.map(message=>message.content);
  if (node.name==='Review Landmark Candidates') {
    assert(!request.messages[1].content.includes('743'), 'The review must be independent of prior coordinates');
  }
  assert.equal(texts.filter(text=>text.includes(sentinel)).length,1,node.name);
  assert(!request.messages.some(message=>message.role==='system'&&message.content.includes(sentinel)));
  assert(!texts.some(text=>forbidden.test(text)),node.name);
  console.log(`PASS ${node.name}`);
}
assert.doesNotMatch(inventory.parameters.jsCode, forbidden);
assert.equal(workflow.nodes.find(node=>node.name==='Load Shared Geometry').parameters.fileSelector,
             "={{ $json.inputs + '/shared-geometry.md' }}");
assert.equal(workflow.nodes.find(node=>node.name==='Read Photos').parameters.fileSelector,
             "={{ $json.inputs + '/input*.{jpeg,jpg,png}' }}");
const archive=workflow.nodes.find(node=>node.name==='Archive Run');
assert.equal(archive.type,'CUSTOM.runArchive');
assert.deepEqual(workflow.connections[archive.name].main[0].map(({node})=>node).sort(),
                 ['Load Shared Geometry','Read Photos']);
