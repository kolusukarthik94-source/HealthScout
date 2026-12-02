const assert=require('node:assert/strict'),fs=require('node:fs');
const dir=require('../frontend/static/js/offline-directory.js');
const rows=JSON.parse(fs.readFileSync(__dirname+'/../data/official_hospitals.json')).hospitals;
function xyz(h){const a=h.latitude*Math.PI/180,b=h.longitude*Math.PI/180;return [Math.cos(a)*Math.cos(b),Math.cos(a)*Math.sin(b),Math.sin(a)];}
let checked=0;
for(const a of rows)for(const b of rows){
 const u=xyz(a),v=xyz(b),cross=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]];
 const independent=6371*Math.atan2(Math.hypot(...cross),u.reduce((sum,x,i)=>sum+x*v[i],0));
 assert(Math.abs(dir.distance(a.latitude,a.longitude,b.latitude,b.longitude)-independent)<1e-7);checked++;
}
console.log(`${checked} offline distances agree with independent vector geometry across all curated hospitals.`);
