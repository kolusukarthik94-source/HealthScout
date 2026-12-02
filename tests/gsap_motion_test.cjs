const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs');
const code=fs.readFileSync(__dirname+'/../frontend/static/js/gsap-motion.js','utf8');
for(const mode of ['normal','reduced','missing']){
 let change,options,calls=0,kills=0;const removed=[];
 const preference={matches:mode==='reduced',addEventListener:(event,fn)=>change=fn};
 const el={classList:{add:n=>assert.equal(n,'hs-revealed')},style:{removeProperty:n=>removed.push(n)}};
 const window={matchMedia:()=>preference};
 if(mode!=='missing')window.gsap={fromTo:(target,from,to)=>{assert.equal(target,el);calls++;options=to;},killTweensOf:()=>kills++};
 vm.runInNewContext(code,{window,Set}); window.HSMotion.reveal(el,99);
 assert.equal(calls,mode==='normal'?1:0);
 if(mode==='normal'){
  assert.ok(options.delay<0.2); assert.equal(options.duration,0.32);
  preference.matches=true;change();assert.equal(kills,1);
  assert.deepEqual(removed,['opacity','transform','transition']);
 }
}
console.log('GSAP: normal entrance, stagger cap, missing library, reduced motion and preference-change cleanup passed.');
