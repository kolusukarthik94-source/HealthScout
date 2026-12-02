// Navigation must remain native so each destination loads its own scripts/styles.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
for(const reduced of [true,false]){
 const handlers={},preference={matches:reduced,addEventListener(){}};
 const document={readyState:'complete',querySelector:()=>null,querySelectorAll:()=>[],addEventListener:(type,fn)=>{(handlers[type]??=[]).push(fn)},startViewTransition:()=>{throw Error('Must not partially replace destination page')},getAnimations:()=>[]};
 const window={matchMedia:()=>preference,location:{origin:'https://healthscout.test'},addEventListener(){}};
 vm.runInNewContext(fs.readFileSync(__dirname+'/../frontend/static/js/motion.js','utf8'),{document,window,fetch:()=>{throw Error('Must not fetch navigation HTML')}});
 for(const route of ['/map','/map?city=Chennai','/emergency?locate=1','/login','#india-map']){
  let prevented=false;
  const anchor={origin:window.location.origin,target:'',href:window.location.origin+route,getAttribute:()=>route,hasAttribute:()=>false};
  const event={target:{closest:()=>anchor},preventDefault(){prevented=true},defaultPrevented:false};
  for(const fn of handlers.click||[])fn(event);
  assert.equal(prevented,false,'Native navigation interrupted for '+route);
 }
}
console.log('Native map, city, GPS, sign-in and anchor navigation preserved with and without reduced motion.');
