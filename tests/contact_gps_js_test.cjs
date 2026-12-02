const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const {normalize} = require('../frontend/static/js/contact-validation.js');
const cases = JSON.parse(fs.readFileSync(__dirname + '/contact_cases.json'));
for (const c of cases) {
    if ('expected' in c) assert.equal(normalize(c.kind, c.value), c.expected);
    else assert.throws(() => normalize(c.kind, c.value),undefined,JSON.stringify(c));
}
const source = fs.readFileSync(__dirname + '/../frontend/static/js/emergency-location.js','utf8');
function harness({secure=true,supported=true}={}) {
    const status={textContent:'',dataset:{origin:'the centre of Hyderabad'}}, button={disabled:false,setAttribute(){},removeAttribute(){}}, form={};
    const captures=[],urls=[],timers=[];
    const window={isSecureContext:secure,location:{assign:url=>urls.push(url)},addEventListener(){}};
    const navigator=supported?{geolocation:{getCurrentPosition:(ok,error,options)=>captures.push({ok,error,options})}}:{};
    vm.runInNewContext(source,{window,navigator,document:{getElementById:id=>({geoStatus:status,emergencyGpsButton:button,emergencyFilterForm:form})[id]},URLSearchParams,
        FormData:class { [Symbol.iterator](){return [['district','Hyderabad'],['oxygen_only','1']][Symbol.iterator]();} },
        setTimeout:fn=>{timers.push(fn);return timers.length;},clearTimeout(){}});
    return {window,status,button,captures,urls,timers};
}
let h=harness();h.window.detectEmergencyLocation();h.window.detectEmergencyLocation();assert.equal(h.captures.length,1);assert.equal(h.button.disabled,true);
assert.equal(h.captures[0].options.enableHighAccuracy,true);
h.captures[0].ok({coords:{latitude:16.3067,longitude:80.4365,accuracy:80}});
assert.equal(h.urls.length,1,'Success must navigate immediately, without another click or timer');
let q=new URL(h.urls[0],'http://localhost').searchParams;
assert.equal(new URL(h.urls[0],'http://localhost').hash,'#emergency-results');
assert.equal(q.get('lat'),'16.306700');assert.equal(q.get('lon'),'80.436500');assert.equal(q.get('oxygen_only'),'1');assert.equal(q.get('accuracy'),'80');
for (const [code,text] of [[1,'blocked'],[2,'could not determine'],[3,'taking too long']]) {
    h=harness();h.window.detectEmergencyLocation();h.captures[0].error({code});assert.ok(h.status.textContent.includes(text));assert.equal(h.button.disabled,false);assert.equal(h.urls.length,0);
}
h=harness();h.window.detectEmergencyLocation();h.timers[0]();h.window.detectEmergencyLocation();h.captures[0].ok({coords:{latitude:0,longitude:0}});assert.equal(h.urls.length,0,'Ignore old callbacks after timeout/retry');
h.captures[1].ok({coords:{latitude:17,longitude:78}});assert.equal(h.urls.length,1);
h=harness();h.window.detectEmergencyLocation();h.captures[0].ok({coords:{latitude:NaN,longitude:78}});assert.equal(h.urls.length,0);assert.equal(h.button.disabled,false);
h=harness({secure:false});h.window.detectEmergencyLocation();assert.equal(h.captures.length,0);assert.ok(h.status.textContent.includes('HTTPS'));
h=harness({supported:false});h.window.detectEmergencyLocation();assert.ok(h.status.textContent.includes('unavailable'));
console.log(`${cases.length} shared contact cases and GPS success/failure/retry scenarios passed.`);
