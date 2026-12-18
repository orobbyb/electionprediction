const fs=require('fs'),vm=require('vm'),assert=require('assert/strict');
const ctx=vm.createContext({window:{},ready:false});vm.runInContext(fs.readFileSync('public/kansas/simulator.js','utf8'),ctx);
const check=code=>vm.runInContext(code,ctx);
check("policyCoding.test={gate:'conditional',values:{water:[1],noise:[1],power:[1]}};");
const run=(draft,weights)=>check('comparePolicy('+JSON.stringify(draft)+','+JSON.stringify(weights)+',{id:"test"})');
const weights={water:5,noise:3,power:5,land:0,benefits:0,transparency:0};
assert.equal(run({gate:'conditional',water:1,noise:1,power:1},weights).label,'In line');
assert.equal(run({gate:'conditional',water:2,noise:2,power:2},weights).label,'Goes beyond');
assert.equal(run({gate:'conditional',water:0,noise:0,power:0},weights).label,'Weaker / contradicts coded terms');
assert.equal(run({gate:'ban',water:1,noise:1,power:1},weights).label,'Conflicting development instruments');
assert.equal(run({gate:'conditional',water:2,noise:0,power:1},weights).label,'Mixed safeguards');
assert.equal(run({gate:'conditional'},{water:0,noise:0,power:0}).score,null);
assert.equal(run({gate:'conditional',water:1,noise:1,power:1},{...weights,land:100}).score,null);
assert.equal(check('policyCoding["pol-waterone"].gate'),undefined);
console.log('PASS: policy alignment, stronger/weaker/mixed terms, categorical conflicts, zero weights, missing evidence and utility scope.');

const evidence=JSON.parse(fs.readFileSync('public/kansas/Kansas_Evidence_Register.json','utf8'));
const ids=new Set(evidence.sources.map(s=>String(s.id)));
for(const r of evidence.records){const c=check('policyCoding['+JSON.stringify(r.id)+']');assert.ok(c,r.id);for(const v of Object.values(c.values||{})){assert.ok([1,2].includes(v[0]));assert.ok(v[2]);for(const id of v[1])assert.ok(ids.has(String(id)),r.id+' source '+id);}}
assert.notEqual(run({gate:'conditional',water:2,noise:1,power:1},{...weights,water:10,noise:1}).score,run({gate:'conditional',water:2,noise:1,power:1},{...weights,water:1,noise:10}).score);
console.log('PASS: every inventory record accounted for, criterion sources resolve, no absent-term zeros, and weights affect fit.');
