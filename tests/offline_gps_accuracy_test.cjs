const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const elements=new Map();
function get(id){if(!elements.has(id))elements.set(id,{value:id==='radius'?'10':'',handlers:{},addEventListener(k,fn){this.handlers[k]=fn;},checkValidity(){return true;},replaceChildren(){},focus(){}});return elements.get(id);}
let success,options;
const document={getElementById:get,addEventListener(){},documentElement:{dataset:{}}};
const window={isSecureContext:true,OfflineDirectory:require('../frontend/static/js/offline-directory.js')};
vm.runInNewContext(fs.readFileSync(__dirname+'/../frontend/static/js/offline-page.js','utf8'),{window,document,navigator:{geolocation:{getCurrentPosition(fn,err,opts){success=fn;options=opts;}}},fetch:()=>new Promise(()=>{}),Number,Math});
get('locate').handlers.click();assert.equal(options.enableHighAccuracy,true);assert.equal(options.maximumAge,0);
success({coords:{latitude:13.08,longitude:80.27,accuracy:2500}});
assert.match(get('locationStatus').textContent,/2500 m \(approximate location\)/);
get('locate').handlers.click();success({coords:{latitude:13.08,longitude:80.27}});
assert.match(get('locationStatus').textContent,/Accuracy unavailable/);
console.log('Offline GPS requests fresh high accuracy and exposes poor or missing accuracy.');
