/* Execute the real client in an in-memory DOM; no browser or private records. */
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
class Element {
    constructor(tag){this.tag=tag;this.children=[];this.attrs={};this.dataset={};this.handlers={};this.value='';this.style={setProperty(){}};this.classList={add(){}};this._text='';}
    set textContent(value){this._text=String(value);this.children=[];}
    get textContent(){return this._text+this.children.map(c=>c.textContent||'').join(' ');}
    append(...nodes){this.children.push(...nodes);} add(n){this.append(n);} replaceChildren(...nodes){this._text='';this.children=nodes;}
    setAttribute(k,v){this.attrs[k]=v;} removeAttribute(k){delete this.attrs[k];} hasAttribute(k){return k in this.attrs;}
    addEventListener(k,fn){this.handlers[k]=fn;}
}
const elements={},intervals=[],timers=new Map(),requests=[],events={};let clock=1700000000000,tid=0;
const get=id=>elements[id]||(elements[id]=new Element('div'));
get('reportDistrict').value='all';get('reportWard').value='icu';
class FakeDate extends Date {constructor(v){super(v===undefined?clock:v);}static now(){return clock;}}
const document={hidden:false,getElementById:get,createElement:tag=>new Element(tag),createElementNS:(_,tag)=>new Element(tag),addEventListener:(k,f)=>events[k]=f};
vm.runInNewContext(fs.readFileSync(__dirname+'/../frontend/static/js/reports.js','utf8'),{document,window:{addEventListener:(k,f)=>events[k]=f},Date:FakeDate,URLSearchParams,AbortController,
    Option:function(label,value){const e=new Element('option');e.textContent=label;e.value=value;return e;},
    setInterval:(fn,ms)=>intervals.push({fn,ms}),setTimeout:(fn,ms)=>{timers.set(++tid,{fn,ms});return tid;},clearTimeout:id=>timers.delete(id),
    fetch:(url,options)=>new Promise((resolve,reject)=>requests.push({url,options,resolve,reject}))});
function data(rev='one',count=6,hospital=1){return {revision:rev,generated_at:clock/1000,valid_until:clock/1000+60,last_reported_at:clock/1000,demo_mode:true,
 selection_required:false,provenance:{bed_source:'demo',sample_hidden:false,reported_at:clock/1000},filters:{district:'all',ward:'icu',hospital_id:hospital},choices:{districts:['Test'],hospitals:[1,2,3].map(id=>({id,name:'Test hospital '+id}))},
 totals:{hospitals:1,current:1,unconfirmed:0,available:count,occupied:20-count,cleaning:0,maintenance:0,total:20},
 hospitals:[{id:hospital,name:'Test hospital '+hospital,current:true,available:count}],fees:[{specialty:'Cardiology',average:900,doctors:1}],history:[],districts:[{district:'Test',current:1,hospitals:1,available:count,occupied:20-count,total:20}]};}
const flush=()=>new Promise(r=>setImmediate(r));
async function reply(request,payload){request.resolve({ok:true,json:async()=>payload});await flush();}
(async()=>{
 assert.equal(requests.length,1);assert.equal(requests[0].options.credentials,'omit');assert.equal(requests[0].options.cache,'no-store');
 const unselected=data('unselected');unselected.selection_required=true;unselected.filters.hospital_id=null;unselected.hospitals=[];unselected.fees=[];unselected.history=[];unselected.districts=[];
 await reply(requests[0],unselected);assert.equal(get('reportContent').hidden,true);assert.equal(get('reportKpis').children.length,0);
 get('reportHospital').value='1';get('reportHospital').handlers.change();await reply(requests.at(-1),data());assert.equal(get('reportContent').hidden,false);assert.match(get('reportHospitalBars').textContent,/Test hospital 1 6/);
 assert.equal(get('bedChartDownload').hidden,false);
 // A real periodic response changes values without a page reload.
 intervals.find(i=>i.ms===15000).fn();await reply(requests.at(-1),data('two',9));assert.match(get('reportHospitalBars').textContent,/1 9/);
 // Newer filter response wins, even when the old response resolves afterward.
 get('reportHospital').value='2';get('reportHospital').handlers.change();const older=requests.at(-1);
 get('reportHospital').value='3';get('reportHospital').handlers.change();const newer=requests.at(-1);
 assert.equal(older.options.signal.aborted,true);await reply(newer,data('new',12,3));await reply(older,data('old',1,2));
 assert.match(get('reportHospitalBars').textContent,/hospital 3 12/);assert.doesNotMatch(get('reportHospitalBars').textContent,/hospital 2/);
 // Expiry clears old data before a response can arrive.
 clock+=61000;intervals.find(i=>i.ms===1000).fn();assert.match(get('reportHospitalBars').textContent,/expired/);assert.equal(get('bedChartDownload').hidden,true);
 requests.at(-1).reject(Error('offline'));await flush();assert.match(get('reportHospitalBars').textContent,/Unable to load/);assert.equal(get('reportKpis').children.length,0);
 events.online();await reply(requests.at(-1),data('recovered',4));assert.match(get('reportHospitalBars').textContent,/hospital 1 4/);
 get('reportDistrict').value='Test';get('reportDistrict').handlers.change();assert.equal(get('reportContent').hidden,true);assert.equal(get('reportHospital').value,'');await reply(requests.at(-1),unselected);assert.equal(get('reportContent').hidden,true);
 events.offline();assert.equal(get('reportKpis').children.length,0);
 const count=requests.length;events['healthscout:connection']({detail:{available:false}});assert.equal(requests.length,count);
 events['healthscout:connection']({detail:{available:true}});assert.equal(requests.length,count+1);await reply(requests.at(-1),data('local-offline',5));assert.equal(get('reportContent').hidden,false);
 console.log('Live report client: periodic updates, stale-response protection, expiry, failure and recovery passed.');
})().catch(e=>{console.error(e);process.exitCode=1;});
