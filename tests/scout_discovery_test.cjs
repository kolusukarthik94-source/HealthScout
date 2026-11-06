const assert=require('node:assert/strict');
const {create}=require('../frontend/static/js/scout-discovery.js');
let checks=0;
function harness(fetcher){let success,failure;const calls=[],results=[],choices=[],errors=[],states=[],timers=new Map(),cleared=[];let id=0;
const geo={watchPosition:(s,e,options)=>{success=s;failure=e;assert.equal(options.maximumAge,0);assert.equal(options.enableHighAccuracy,true);assert.equal(options.timeout,30000);return 7;},clearWatch:n=>cleared.push(n)};
const api=create({fetchJSON:async(path,options)=>{calls.push({path,options});return fetcher(path,options);},geolocation:geo,onResults:(...v)=>results.push(v),onChoices:v=>choices.push(v),onError:v=>errors.push(v),onStatus:v=>states.push(v),setTimer:fn=>{timers.set(++id,fn);return id;},clearTimer:n=>timers.delete(n)});
return {api,calls,results,choices,errors,states,timers,cleared,position:coords=>success({coords}),error:code=>failure({code})};}
const tick=()=>new Promise(resolve=>setImmediate(resolve));
(async()=>{
let h=harness(path=>path.includes('places')?{places:[{id:1,name:'Chennai'},{id:2,name:'Chennai suburb'}]}:{hospitals:[{name:'Public hospital'}]});await h.api.searchCity('chennai');assert.equal(h.calls.length,2);assert.ok(h.calls[1].path.includes('place_id=1'));assert.equal(h.results.length,1);checks++;
h=harness(()=>({places:[{id:1,name:'Chennai'},{id:3,name:'Chennai'}]}));await h.api.searchCity('chennai');assert.equal(h.calls.length,1);assert.equal(h.choices[0].length,2);checks++;
h=harness(()=>({places:[]}));await h.api.searchCity('unknown');assert.equal(h.results.length,0);assert.match(h.errors[0],/No matching/);checks++;
h=harness(()=>({hospitals:[]}));h.api.locate();await h.position({latitude:13,longitude:80,accuracy:50});await tick();assert.equal(h.cleared[0],7);assert.equal(h.calls[0].path,'/api/v1/india/nearby');assert.equal(h.calls[0].options.method,'POST');assert.deepEqual(JSON.parse(h.calls[0].options.body),{latitude:13,longitude:80,radius_km:10,verified_only:true});assert.equal(h.results[0][1].accuracy,50);checks++;
h=harness(()=>({hospitals:[]}));h.api.locate();h.api.cancel();await h.position({latitude:13,longitude:80});assert.equal(h.calls.length,0);assert.equal(h.timers.size,0);assert.ok(h.cleared.includes(7));checks++;
h=harness(()=>({}));h.api.locate();h.error(1);assert.match(h.errors[0],/blocked/);assert.equal(h.calls.length,0);assert.equal(h.timers.size,0);checks++;
h=harness(()=>({}));h.api.locate();[...h.timers.values()][0]();await h.position({latitude:13,longitude:80});assert.equal(h.calls.length,0);assert.match(h.errors[0],/did not return a location/);checks++;
let resolve;h=harness(()=>new Promise(r=>resolve=r));const pending=h.api.searchCity('Chennai');h.api.cancel();resolve({places:[{id:1,name:'Chennai'}]});await pending;assert.equal(h.calls.length,1);assert.equal(h.results.length,0);checks++;
h=harness(()=>{throw Error('Catalogue unavailable');});await h.api.searchCity('Chennai');assert.equal(h.errors[0],'Catalogue unavailable');assert.equal(h.results.length,0);checks++;
h=harness(()=>({hospitals:[]}));h.api.locate();await h.position({latitude:13,longitude:80});await h.position({latitude:13,longitude:80});assert.equal(h.calls.length,1);checks++;
console.log(`${checks} direct-search, GPS privacy and cancellation checks passed.`);
})().catch(e=>{console.error(e);process.exitCode=1;});
// Radius endpoints and optional map listings survive the GPS request unchanged.
(async()=>{
 for(const radius of [2,50]){
  const h=harness(()=>({hospitals:[]}));h.api.locate(radius,false);
  await h.position({latitude:13,longitude:80});
  const body=JSON.parse(h.calls[0].options.body);
  assert.equal(body.radius_km,radius);assert.equal(body.verified_only,false);
 }
 console.log('2–50 km boundaries and explicit public-listing choice passed.');
})().catch(e=>{console.error(e);process.exitCode=1;});

// Some embedded providers invoke the position callback synchronously. Still stop the watch.
(async()=>{const cleared=[];let calls=0;const api=create({geolocation:{watchPosition:ok=>{ok({coords:{latitude:13,longitude:80,accuracy:30}});return 42;},clearWatch:id=>cleared.push(id)},fetchJSON:async()=>{calls++;return{hospitals:[]}}});api.locate();await tick();assert.deepEqual(cleared,[42]);assert.equal(calls,1);api.cancel();console.log('Synchronous provider watch is stopped after its first fix.');})().catch(e=>{console.error(e);process.exitCode=1});
