const assert=require('node:assert/strict');
const {attach}=require('../frontend/static/js/road-routing.js');
class Element {
 constructor(){this.children=[];this.handlers={};this.textContent='';}
 append(...items){this.children.push(...items);}
 setAttribute(k,v){this[k]=v;}
 removeAttribute(k){delete this[k];}
 addEventListener(k,v){this.handlers[k]=v;}
}
const document={createElement:()=>new Element(),createTextNode:text=>text};
(async()=>{
 const panel=new Element(), calls=[];
 attach(panel,{latitude:16.5,longitude:80.6,kind:'gps'},{latitude:16.44,longitude:80.58},document,async(url,options)=>{
  calls.push({url,options});return {ok:true,json:async()=>({distance_km:8.8,duration_minutes:13,snap_distance_m:200})};
 });
 assert.equal(calls.length,0); // No external request before the deliberate click.
 const [notice,button,result]=panel.children[0].children;
 assert.match(notice.textContent,/logs requests/);
 await button.handlers.click();
 assert.match(result.textContent,/8.8 km driving · about 13 min/);
 assert.match(result.textContent,/No live traffic/);assert.match(result.textContent,/200 m/);
 assert.equal(calls[0].url,'/api/v1/india/driving-route');assert.equal(calls[0].options.credentials,'omit');
 assert.deepEqual(JSON.parse(calls[0].options.body),{latitude:16.5,longitude:80.6,destination_latitude:16.44,destination_longitude:80.58});
 assert.equal(button.disabled,false);
 for(const reply of [()=>{throw new TypeError('network error');},()=>({ok:false,json:async()=>({detail:'Please wait a moment.'})}),()=>({ok:true,json:async()=>({distance_km:NaN,duration_minutes:2})})]){
  const root=new Element();attach(root,{latitude:16.5,longitude:80.6},{latitude:16.44,longitude:80.58},document,reply);
  const [,btn,msg]=root.children[0].children;await btn.handlers.click();assert.doesNotMatch(msg.textContent,/km driving/);assert.equal(btn.disabled,false);assert.equal(btn.textContent,'Retry driving route');
 }
 console.log('Road routing: explicit consent, units, privacy, attribution, errors and retry passed.');
})().catch(e=>{console.error(e);process.exitCode=1;});
