const assert = require('node:assert/strict');
const {mount} = require('../frontend/static/js/emergency-nearby.js');
const Discovery = require('../frontend/static/js/scout-discovery.js');
let checks = 0;
const tick = () => new Promise(resolve => setImmediate(resolve));
class Element {
    constructor(tag = 'div') { this.tag = tag; this.children = []; this.handlers = {}; this.hidden = false; this.value = '10'; this.textContent = ''; }
    append(...nodes) { this.children.push(...nodes); }
    replaceChildren(...nodes) { this.children = nodes; }
    setAttribute(name, value) { this[name] = value; }
    removeAttribute(name) { delete this[name]; }
    addEventListener(name, handler) { this.handlers[name] = handler; }
    focus() { this.focused = true; }
    scrollIntoView() { this.scrolled = true; }
}
const ids = ['emergency-live-search','emergencyLiveStatus','emergencyLiveRetry','emergencyLiveRadius','emergencyVerifiedOnly','emergencyLiveCancel','emergencyLiveResults','emergencyLiveCards','emergencyLiveMore','emergencyLiveCount','emergencyLiveEmpty','emergencyLiveSource','emergencyLiveHeading'];
const fixture = {hospitals: Array.from({length:8}, (_,i) => ({id:'node/'+(i+1),name:'Hospital '+i,distance_km:8-i,latitude:13,longitude:80,phone:'+914412345678'})),snapshot_date:'2026-10-25'};
function harness({response = fixture, denied = false, failed = false} = {}) {
    const elements = Object.fromEntries(ids.map(id => [id, new Element()]));
    elements.emergencyVerifiedOnly.checked = true;
    const positions = [], requests = [], stopped = [], events = {}, timers = new Map(); let nextTimer = 0;
    const document = {getElementById:id => elements[id],createElement:tag => new Element(tag)};
    const window = {HealthScoutRouting:{attach(){throw Error("Removed routing panel must not be attached");}},isSecureContext:true, navigator:{geolocation:{watchPosition(ok, error, options) {positions.push({ok,error,options});return positions.length;}, clearWatch:id => stopped.push(id)}},
        ScoutDiscovery:{create:options => Discovery.create({...options,setTimer:fn=>{timers.set(++nextTimer,fn);return nextTimer;},clearTimer:id=>timers.delete(id)})},
        fetch:async(path, options) => {requests.push({path,options});if(failed)throw Error('Connection lost');return {ok:!denied,json:async()=>denied?{detail:'Catalogue unavailable'}:response};},
        addEventListener:(name,handler)=>events[name]=handler};
    mount(window, document);
    return {elements,positions,requests,stopped,events,timers,position:async(index=0)=>{await positions[index].ok({coords:{latitude:13.0827,longitude:80.2707,accuracy:30}});await tick();}};
}
(async()=>{
    let h=harness();assert.equal(h.positions.length,1);assert.equal(h.positions[0].options.maximumAge,0);assert.ok(h.elements.emergencyLiveRetry.disabled);assert.ok(h.elements.emergencyVerifiedOnly.disabled);h.elements.emergencyLiveRetry.handlers.click();assert.equal(h.positions.length,1);checks++;
    await h.position();assert.equal(h.requests[0].path,'/api/v1/india/nearby');assert.equal(h.requests[0].options.method,'POST');assert.equal(h.requests[0].options.credentials,'omit');assert.equal(h.requests[0].options.cache,'no-store');assert.deepEqual(JSON.parse(h.requests[0].options.body),{latitude:13.0827,longitude:80.2707,radius_km:10,verified_only:true});checks++;
    const first=h.elements.emergencyLiveCards.children[0];assert.equal(first.children[0].children[1].children[0].textContent,'1.0 km');assert.equal(first.children[0].children[1].children[1].textContent,'Straight-line distance');assert.equal(first.children[0].children[1].children.length,2);const route=new URL(first.children[2].children[1].href);assert.equal(route.searchParams.get('travelmode'),'driving');assert.equal(route.searchParams.get('destination'),'13,80');assert.equal(route.searchParams.has('origin'),false);assert.match(first.children[1].textContent,/confirm beds/);assert.equal(h.elements.emergencyLiveCards.children.length,6);assert.ok(h.elements.emergencyLiveHeading.focused);assert.match(h.elements.emergencyLiveStatus.textContent,/30 m/);checks++;
    h.elements.emergencyLiveMore.handlers.click();assert.equal(h.elements.emergencyLiveCards.children.length,8);assert.ok(h.elements.emergencyLiveMore.hidden);checks++;
    h.elements.emergencyLiveRadius.value='20';h.elements.emergencyLiveRadius.handlers.change();assert.equal(h.elements.emergencyLiveCards.children.length,0);await h.position(1);assert.equal(JSON.parse(h.requests[1].options.body).radius_km,20);checks++;
    assert.equal(h.elements.emergencyVerifiedOnly.disabled,false);h.elements.emergencyVerifiedOnly.checked=false;h.elements.emergencyVerifiedOnly.handlers.change();assert.ok(h.elements.emergencyVerifiedOnly.disabled);assert.equal(h.elements.emergencyLiveCards.children.length,0);await h.position(2);assert.equal(JSON.parse(h.requests[2].options.body).verified_only,false);assert.equal(h.elements.emergencyVerifiedOnly.disabled,false);checks++;
    h=harness();h.positions[0].error({code:1});assert.match(h.elements.emergencyLiveStatus.textContent,/blocked/);assert.ok(h.elements.emergencyLiveResults.hidden);assert.ok(!h.elements.emergencyLiveRetry.disabled);assert.equal(h.requests.length,0);checks++;
    h=harness();h.elements.emergencyLiveCancel.handlers.click();await h.position();assert.equal(h.requests.length,0);assert.match(h.elements.emergencyLiveStatus.textContent,/cancelled/);assert.equal(h.elements.emergencyVerifiedOnly.disabled,false);checks++;
    h=harness();h.events.pagehide();await h.position();assert.equal(h.requests.length,0);assert.ok(h.stopped.length);checks++;
    h=harness();[...h.timers.values()][0]();await h.position();assert.equal(h.requests.length,0);assert.match(h.elements.emergencyLiveStatus.textContent,/timed out/);checks++;
    h=harness({response:{hospitals:[],snapshot_date:'2026-10-25'}});await h.position();assert.ok(!h.elements.emergencyLiveEmpty.hidden);assert.ok(!h.elements.emergencyLiveResults.hidden);assert.equal(h.elements.emergencyLiveCards.children.length,0);checks++;
    for(const options of [{denied:true},{failed:true},{response:{}}]){h=harness(options);await h.position();assert.ok(h.elements.emergencyLiveResults.hidden);assert.ok(!h.elements.emergencyLiveRetry.disabled);checks++;}
    h=harness({response:{hospitals:[{name:'<img onerror=alert(1)>',distance_km:1,id:'javascript:evil',phone:'bad'}]}});await h.position();assert.equal(h.elements.emergencyLiveCards.children[0].children[0].children[0].children[1].textContent,'<img onerror=alert(1)>');assert.equal(h.elements.emergencyLiveCards.children[0].children[2].children.length,0);checks++;
    console.log(`${checks} emergency GPS, distance, privacy, failure and rendering checks passed.`);
})().catch(e=>{console.error(e);process.exitCode=1;});
