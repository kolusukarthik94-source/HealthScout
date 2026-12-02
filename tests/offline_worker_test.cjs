const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const handlers={},stores=new Map();let network=true;
const store=name=>{if(!stores.has(name))stores.set(name,new Map());const m=stores.get(name);return{addAll:async urls=>{for(const u of urls){assert.equal(u.cache,'reload','new releases must bypass stale HTTP assets');const key=new URL(u.url).pathname;m.set(key,new Response('public:'+key))}},match:async req=>m.get(typeof req==='string'?req:new URL(req.url).pathname)?.clone(),put:async(req,r)=>m.set(typeof req==='string'?req:new URL(req.url).pathname,r)};};
const sandbox={self:{location:{origin:'https://healthscout.test'},addEventListener:(n,f)=>handlers[n]=f,skipWaiting:async()=>{},clients:{claim:async()=>{}}},caches:{open:async n=>store(n),keys:async()=>[...stores.keys()],delete:async n=>stores.delete(n)},fetch:async()=>{if(!network)throw new Error('offline');return new Response('server')},AbortController,Request,Response,URL,setTimeout,clearTimeout};
vm.runInNewContext(fs.readFileSync(require('node:path').join(__dirname,'../frontend/static/service-worker.js'),'utf8'),sandbox);
async function event(name,extra={}){let pending=[],response;handlers[name]({...extra,waitUntil:p=>pending.push(p),respondWith:p=>response=p});await Promise.all(pending);return response?await response:null;}
const request=(route,method='GET',mode='cors')=>({url:'https://healthscout.test'+route,method,mode});
(async()=>{
 stores.set('healthscout-cache-v3-private',new Map());stores.set('another-app-cache',new Map());
 await event('install');await event('activate');assert(!stores.has('healthscout-cache-v3-private'));assert(stores.has('another-app-cache'));
 for(const r of [request('/api/v1/appointments'),request('/api/v1/india/nearby','POST'),request('/logout','POST'),request('/static/data/offline-hospitals.json?patient=123')])assert.equal(await event('fetch',{request:r}),null);
 assert.equal(await event('fetch',{request:{url:'https://tiles.example.com/1.png',method:'GET',mode:'cors'}}),null);
 const page=await event('fetch',{request:request('/my-bookings','GET','navigate')});assert.equal(await page.text(),'server');
 network=false;
 const fallback=await event('fetch',{request:request('/my-bookings','GET','navigate')});assert.equal(await fallback.text(),'public:/static/offline.html');
 const pack=await event('fetch',{request:request('/static/data/offline-hospitals.json')});assert.equal(await pack.text(),'public:/static/data/offline-hospitals.json');
 let status;await event('message',{data:{type:'HEALTHSCOUT_OFFLINE_STATUS'},ports:[{postMessage:s=>status=s}]});assert.equal(status.ready,true);
 for(const m of stores.values())assert(!m.has('/my-bookings'));
 sandbox.fetch=async()=>new Response('unavailable',{status:503});const outage=await event('fetch',{request:request('/admin','GET','navigate')});assert.equal(await outage.text(),'public:/static/offline.html');
 sandbox.fetch=async()=>new Response('denied',{status:403});assert.equal((await event('fetch',{request:request('/admin','GET','navigate')})).status,403);
 console.log('Offline worker: public-only caching, navigation fallback, POST exclusion and readiness tests passed.');
})().catch(e=>{console.error(e);process.exitCode=1;});
