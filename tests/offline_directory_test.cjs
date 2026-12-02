const assert=require('node:assert/strict');
const fs=require('node:fs');const path=require('node:path');
const dir=require('../frontend/static/js/offline-directory.js');
const pack=dir.validatePack(JSON.parse(fs.readFileSync(path.join(__dirname,'../frontend/static/data/offline-hospitals.json'),'utf8')));
assert.equal(pack.hospitals.length,86);
assert(dir.search(pack.hospitals,{query:'chennai'}).length>0);
assert(dir.search(pack.hospitals,{query:'CHENNAI',state:'Tamil Nadu'}).every(h=>h.city==='Chennai'));
assert.equal(dir.search(pack.hospitals,{query:'not-a-real-place-xyz'}).length,0);
assert.equal(dir.distance(13,80,13,80),0);assert.equal(dir.distance(null,80,13,80),null);
const gps={latitude:13.080831,longitude:80.277395};const nearest=dir.search(pack.hospitals,{location:gps,radius:2});
assert(nearest.length>0);assert(nearest.every(h=>h.distance_km<=2));
assert.throws(()=>dir.search(pack.hospitals,{location:gps,radius:51}));assert.throws(()=>dir.search(pack.hospitals,{location:gps,radius:1}));
assert.equal(dir.safeURL('javascript:alert(1)'),null);assert.equal(dir.safeURL('https://me:pw@example.com'),null);
assert.throws(()=>dir.validatePack({schema_version:1,source_checked_at:'today',hospitals:[{code:'DEMO-1'}]}));
assert.throws(()=>dir.validatePack({...pack,hospitals:[pack.hospitals[0],pack.hospitals[0]]}));
for(const h of pack.hospitals){for(const k of Object.keys(h))assert(!/bed|patient|password|appointment|fee|rating|doctor|user/i.test(k),k);}
const before=JSON.stringify(pack);dir.search(pack.hospitals,{location:gps,radius:50});assert.equal(JSON.stringify(pack),before);
console.log('Offline directory: search, radius, provenance, immutable data and privacy tests passed.');
