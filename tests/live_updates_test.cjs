/* Exercise asynchronous refreshes without a browser or any saved patient data. */
const fs=require('fs'),vm=require('vm'),assert=require('assert/strict');
function setup(page='bookings') {
  let clock=2000;
  const requests=[],intervals=[],events={},windowEvents={};
  const bar={dataset:{}},button={disabled:false,addEventListener:(event,fn)=>button[event]=fn},reload={hidden:true};
  const status={textContent:'',closest:()=>bar};
  const control={disabled:false};
  function region(content='pending') {return {dataset:{liveRegion:'records'},innerHTML:content,childNodes:[content],dirty:false,
    classList:{values:new Set(),add(k){this.values.add(k)},remove(k){this.values.delete(k)}},
    contains:()=>false,querySelector(selector){return this.dirty?{}:null},querySelectorAll:()=>[],
    replaceChildren(...nodes){this.innerHTML=nodes.join('');this.childNodes=nodes;}};}
  const live=region();
  function root(records,revision='1') {return {dataset:{livePage:page,bedRevision:revision,bedUsable:'1'},
    querySelector(selector){return {'[data-live-status]':status,'[data-live-refresh]':button,'[data-live-reload]':reload}[selector]},
    querySelectorAll(selector){return selector==='[data-live-region]'?[records]:selector.startsWith('form')?[control]:[]},
    addEventListener(){}};}
  const current=root(live);
  const document={body:{dataset:{liveViewer:'2:citizen:None'}},hidden:false,activeElement:{},
    querySelector:()=>current,addEventListener:(e,f)=>events[e]=f,dispatchEvent(){}};
  class Clock extends Date {constructor(){super(clock)}static now(){return clock}}
  vm.runInNewContext(fs.readFileSync(__dirname+'/../frontend/static/js/live-updates.js','utf8'),{
    document,window:{addEventListener:(e,f)=>windowEvents[e]=f},location:{href:'http://localhost/my-bookings?msg=Saved'},
    URL,AbortController,Event,Date:Clock,Map,setTimeout:()=>1,clearTimeout(){},
    setInterval:(f,ms)=>intervals.push({f,ms}),
    DOMParser:class{parseFromString(payload){return {querySelector:()=>root(region(payload.content),payload.revision)}}},
    fetch:(url,options)=>new Promise((resolve,reject)=>requests.push({url,options,resolve,reject}))
  });
  const flush=()=>new Promise(r=>setImmediate(r));
  async function reply(content='pending',opts={}){
    requests.at(-1).resolve({ok:true,status:200,headers:{get:key=>key==='X-HealthScout-Viewer'?(opts.viewer||'2:citizen:None'):'text/html'},
      text:async()=>({content,revision:opts.revision||'1'}),...opts});await flush();
  }
  async function tick(){clock+=15000;intervals[0].f();await flush()}
  return {requests,live,current,control,status,button,reload,document,events,windowEvents,reply,tick,flush,advance:()=>clock+=15000};
}
(async()=>{
  const s=setup();assert.equal(s.requests.length,1);assert.equal(s.requests[0].options.credentials,'same-origin');assert.equal(s.requests[0].options.cache,'no-store');assert.equal(s.requests[0].url.search,'');
  await s.reply();await s.tick();await s.reply('confirmed');assert.equal(s.live.innerHTML,'confirmed');assert.match(s.status.textContent,/Checked/);
  s.live.dirty=true;await s.tick();await s.reply('completed');assert.equal(s.live.innerHTML,'confirmed');assert.match(s.status.textContent,/Finish/);
  s.live.dirty=false;await s.tick();await s.reply('completed');assert.equal(s.live.innerHTML,'completed');
  await s.tick();s.requests.at(-1).reject(Error('offline'));await s.flush();assert(s.live.classList.values.has('live-stale'));assert.match(s.status.textContent,/last received/);
  await s.tick();const delayed=s.requests.at(-1);s.windowEvents.offline();assert(delayed.options.signal.aborted);await s.reply('stale response');assert.equal(s.live.innerHTML,'completed');
  s.document.hidden=true;s.advance();const count=s.requests.length;s.events.visibilitychange();await s.tick();assert.equal(s.requests.length,count);
  s.document.hidden=false;s.events.visibilitychange();await s.reply('recovered');assert.equal(s.live.innerHTML,'recovered');assert(!s.live.classList.values.has('live-stale'));
  await s.tick();await s.reply('',{status:401,ok:false});assert.equal(s.live.innerHTML,'');assert(s.reload.hidden===false);assert(s.button.disabled);assert(s.control.disabled);
  const a=setup();await a.reply('other account',{viewer:'3:citizen:None'});assert.equal(a.live.innerHTML,'');assert.match(a.status.textContent,/access changed/);
  const b=setup('workspace-1-beds');await b.reply('New counts',{revision:'2'});assert.equal(b.live.innerHTML,'New counts');assert.equal(b.current.dataset.bedRevision,'1');assert(b.control.disabled);assert(!b.reload.hidden);assert.match(b.status.textContent,/Reload before saving/);
  const c=setup();await c.reply();await c.tick();await c.reply('',{status:503,ok:false});assert.equal(c.live.innerHTML,'pending');assert.match(c.status.textContent,/unavailable/);
  const local=setup();await local.reply();local.windowEvents.offline();const localCount=local.requests.length;
  local.events['healthscout:connection']({detail:{available:false}});assert.equal(local.requests.length,localCount);
  local.events['healthscout:connection']({detail:{available:true}});assert.equal(local.requests.length,localCount+1);await local.reply('confirmed offline');assert.equal(local.live.innerHTML,'confirmed offline');
  console.log('Private live refresh: updates, edit protection, errors, recovery, stale responses, hidden pages, account changes and census conflicts passed.');
})().catch(error=>{console.error(error);process.exitCode=1});
