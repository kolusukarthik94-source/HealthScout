const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const events={},windows={},requests=[],messages=[];const region={dataset:{availabilityRegion:'beds'},removeAttribute(){},replaceChildren(...v){this.content=v},contains:()=>false};
const document={hidden:false,querySelector:()=>region,getElementById:()=>null,querySelectorAll:s=>s==='[data-availability-region]'?[region]:[],addEventListener:(k,f)=>events[k]=f,dispatchEvent:e=>messages.push(e),createElement:()=>({setAttribute(){}})};
vm.runInNewContext(fs.readFileSync(__dirname+'/../frontend/static/js/availability.js','utf8'),{document,window:{addEventListener:(k,f)=>windows[k]=f},location:{href:'http://localhost/hospitals/1'},URL,Date,AbortController,setInterval(){},setTimeout,clearTimeout,CustomEvent:class{constructor(type,options){this.type=type;Object.assign(this,options)}},DOMParser:class{parseFromString(){return{querySelector:()=>({childNodes:['fresh local report'],hasAttribute:()=>false})}}},fetch:(url,options)=>new Promise(resolve=>requests.push({url,options,resolve}))});
(async()=>{
 windows.offline();assert(region.content.length===1);
 events['healthscout:connection']({detail:{available:false}});assert.equal(requests.length,0);
 events['healthscout:connection']({detail:{available:true}});assert.equal(requests.length,1);assert.equal(requests[0].options.credentials,'omit');
 requests[0].resolve({ok:true,redirected:false,text:async()=>''});await new Promise(r=>setImmediate(r));assert.equal(region.content[0],'fresh local report');
 console.log('Public availability: failed internet signal clears counts; reachable local server restores fresh report.');
})().catch(e=>{console.error(e);process.exitCode=1});
