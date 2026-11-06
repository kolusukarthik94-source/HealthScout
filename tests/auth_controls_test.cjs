const assert = require('node:assert/strict'), fs = require('node:fs'), vm = require('node:vm');
const field = {type:'password'}, attributes = {}, listeners = {}, formEvents = {}, windowEvents = {}, documentEvents = {};
const toggle = {hidden:true,textContent:'',setAttribute:(k,v)=>attributes[k]=v,addEventListener:(k,v)=>listeners[k]=v};
const form = {querySelector:q=>q.includes('input')?field:toggle,addEventListener:(k,v)=>formEvents[k]=v};
let focused=false;
const document = {documentElement:{lang:'en'},querySelector:()=>form,getElementById:()=>({focus(){focused=true}}),addEventListener:(k,v)=>documentEvents[k]=v};
vm.runInNewContext(fs.readFileSync(__dirname+'/../frontend/static/js/auth-controls.js','utf8'),{
 document,window:{addEventListener:(k,v)=>windowEvents[k]=v},TRANSLATIONS:{en:{showPassword:'Show password',hidePassword:'Hide password'},hi:{showPassword:'दिखाएँ',hidePassword:'छिपाएँ'}}
});
assert.equal(toggle.hidden,false); assert.equal(field.type,'password'); assert(focused);
listeners.click(); assert.equal(field.type,'text'); assert.equal(attributes['aria-pressed'],'true');
document.documentElement.lang='hi'; documentEvents['healthscout:language'](); assert.equal(toggle.textContent,'छिपाएँ');
formEvents.submit(); assert.equal(field.type,'password'); assert.equal(attributes['aria-pressed'],'false');
listeners.click(); windowEvents.pageshow(); assert.equal(field.type,'password'); assert.equal(toggle.textContent,'दिखाएँ');
console.log('Password visibility: keyboard-native button state, language, submit/history remasking and error focus passed.');
