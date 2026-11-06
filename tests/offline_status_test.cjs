const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync(__dirname+'/../frontend/static/js/offline-status.js','utf8');
async function run(serverUp){
 const events=[],hint={textContent:''},label={textContent:''};let requests=0;
 const window={isSecureContext:true,addEventListener(){}};
 const document={readyState:'complete',hidden:false,getElementById:id=>id==='offlineConnectionHint'?hint:label,dispatchEvent:e=>events.push(e),addEventListener(){}};
 vm.runInNewContext(source,{window,document,navigator:{onLine:false,serviceWorker:{register:async()=>{throw Error('storage denied')},getRegistration:async()=>{throw Error('storage denied')}}},CustomEvent:class{constructor(type,init){this.type=type;Object.assign(this,init)}},AbortController,setTimeout,clearTimeout,setInterval(){},fetch:async()=>{requests++;if(!serverUp)throw Error('server stopped');return{ok:true,json:async()=>({status:'ok'})}}});
 await new Promise(r=>setImmediate(r));
 assert.equal(requests,1,'local server is probed even if worker storage is denied');
 assert.equal(events.find(e=>e.type==='healthscout:connection').detail.available,serverUp);
 assert.equal(events.find(e=>e.type==='healthscout:offline-ready').detail.ready,false);
 assert.equal(hint.textContent,serverUp?'':'Server unavailable · ');
}
(async()=>{await run(true);await run(false);console.log('Offline status: browser offline with reachable localhost, stopped server and denied storage passed.');})().catch(e=>{console.error(e);process.exitCode=1});
