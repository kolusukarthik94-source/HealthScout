// Use the same appearance preference as the main app, including when offline.
try {
 const theme = localStorage.getItem('healthscout_theme') || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
 document.documentElement.dataset.theme = theme === 'dark' ? 'dark' : 'light';
} catch {}
(function(){'use strict';
const $=id=>document.getElementById(id),api=window.OfflineDirectory;
let pack=null,location=null,filtered=[],shown=12,locationRequest=0,removed=false;
const el=(tag,text,cls)=>{const n=document.createElement(tag);if(text)n.textContent=text;if(cls)n.className=cls;return n;};
function link(text,url){const a=el('a',text);a.href=url;return a;}
function card(h){
 const node=el('article',null,'hospital');node.tabIndex=-1;node.append(el('p',h.city+' · '+h.state,'place'),el('h3',h.name),el('p',h.address||'Address not listed in the saved source.'));
 if(h.distance_km!==null)node.append(el('p',h.distance_km.toFixed(1)+' km · straight-line estimate','distance'));
 const digits=String(h.phone||'').replace(/[\s()-]/g,'');
 if(/^\+?\d{6,15}$/.test(digits))node.append(link('Call '+h.phone,'tel:'+digits));else node.append(el('p','Phone not listed in the saved source.'));
 node.append(el('p','Beds: Unknown · no live report in offline mode','unknown'));
 const details=el('details');details.append(el('summary','Source & checking date'),el('p',h.source_name+' · checked '+h.source_checked_at));
 const url=api.safeURL(h.source_url);if(url){const a=link('Open official source (internet needed)',url);a.target='_blank';a.rel='noopener noreferrer';details.append(a);}
 if(h.location_note)details.append(el('p',h.location_note));
 const map=api.safeURL(h.location_source_url);if(map){const a=link('Map source (internet needed)',map);a.target='_blank';a.rel='noopener noreferrer';details.append(a);}
 node.append(details);return node;
}
function render(){
 $('results').replaceChildren();
 $('more').hidden=true;
 $('clearFilters').hidden=!($('query').value||$('state').value||location);
 if(!pack||removed)return;
 try{filtered=api.search(pack.hospitals,{query:$('query').value,state:$('state').value,location,radius:Number($('radius').value)});}catch(e){$('resultsStatus').textContent=e.message;return;}
 $('resultsStatus').textContent=filtered.length+' saved listing'+(filtered.length===1?'':'s')+(location?' within '+$('radius').value+' km':'')+' · beds unknown';
 if(!filtered.length)$('results').append(el('p','No saved listings match. Try another city, clear the state filter or increase your radius. Offline coverage is limited.','empty'));
 filtered.slice(0,shown).forEach(h=>$('results').append(card(h)));
 $('more').hidden=shown>=filtered.length;
}
function resetSearch(){shown=12;render();}
$('searchForm').addEventListener('submit',e=>{e.preventDefault();resetSearch();});$('query').addEventListener('input',resetSearch);$('state').addEventListener('change',resetSearch);$('radius').addEventListener('change',resetSearch);
$('more').addEventListener('click',()=>{const next=shown;shown+=12;render();$('results').children[next]?.focus({preventScroll:true});});
$('clearFilters').addEventListener('click',()=>{$('query').value='';$('state').value='';$('radius').value='10';clearLocation();$('query').focus();});
function clearLocation(){locationRequest++;location=null;$('clearLocation').hidden=true;$('locate').disabled=false;$('locationStatus').textContent='Location cleared. GPS coordinates are never saved.';resetSearch();}
$('clearLocation').addEventListener('click',clearLocation);
$('locate').addEventListener('click',()=>{
 if(!navigator.geolocation||!window.isSecureContext){$('locationStatus').textContent='Location is unavailable here. Search by city instead.';return;}
 if(!$('radius').checkValidity()){$('radius').reportValidity();return;}
 const token=++locationRequest;$('locate').disabled=true;$('locationStatus').textContent='Waiting for your device location…';
 navigator.geolocation.getCurrentPosition(p=>{
  if(token!==locationRequest)return;$('locate').disabled=false;
  if(!api.validLocation(p.coords.latitude,p.coords.longitude)){$('locationStatus').textContent='Location could not be verified. Search by city instead.';return;}
  location={latitude:p.coords.latitude,longitude:p.coords.longitude};$('clearLocation').hidden=false;
  $('locationStatus').textContent='Calculated from your device location' + (Number.isFinite(p.coords.accuracy) && p.coords.accuracy >= 0 ? ' · Accuracy about ' + Math.round(p.coords.accuracy) + ' m' + (p.coords.accuracy > 1000 ? ' (approximate location)' : '') : ' · Accuracy unavailable') + '. Straight-line estimate; no road or traffic data.';resetSearch();
 },e=>{if(token!==locationRequest)return;$('locate').disabled=false;$('locationStatus').textContent=e.code===1?'Location permission was not granted. City search still works.':'Your device could not get a location. City search still works.';},{timeout:30000,maximumAge:0,enableHighAccuracy:true});
});
$('checkConnection').addEventListener('click',async()=>{const b=$('checkConnection');b.disabled=true;await window.HealthScoutOffline.probe();b.disabled=false;await window.HealthScoutOffline.showReady();});
document.addEventListener('healthscout:connection',e=>{$('connection').textContent=e.detail.available?'HealthScout server reachable':'Server connection unavailable';});
document.addEventListener('healthscout:offline-ready',e=>{$('cacheStatus').textContent=e.detail.ready?'Offline pack saved in this browser.':'Open HealthScout with a connection to finish the offline download.';});
$('guideForm').addEventListener('submit',e=>{
 e.preventDefault();const q=$('guideInput').value.trim();$('guideInput').value='';if(!q)return;
 const answer=window.ScoutGuide.reply(q,{lang:'en',path:'/static/offline.html'});
 if(answer.request?.kind==='city'){
  if(!pack){$('guideReply').textContent='The saved directory is unavailable. Reconnect to download it first.';return;}
  clearLocation();$('state').value='';$('query').value=answer.request.city;resetSearch();
  $('guideReply').textContent=filtered.length?filtered.length+' saved hospital listings found. Results are above; beds are unknown.':'No saved listings match that city. This directory has limited coverage.';
  $('directory').scrollIntoView({behavior:'auto'});
 }else if(answer.request?.kind==='location'){$('guideReply').textContent='Tap “Use my live location” above. Your device may need a connection to locate you.';}
 else if(/(?:book|appointment|slot|cancel|confirm|bed|report|staff|admin|sign.?in|log.?in)/i.test(q)&&!window.ScoutGuide.isSensitive(q)){
  $('guideReply').textContent=/(bed|report)/i.test(q)?'Bed availability is unknown offline. Staff must publish a current report through the connected app.':'Use the connected app for bookings or staff actions. Nothing is submitted or queued from this offline page.';
 }else if(answer.request?.kind==='navigate'){$('guideReply').textContent='Use “Return to app” when the server is reachable. This page only searches saved public listings.';}
 else $('guideReply').textContent=answer.text;
});
$('removeData').addEventListener('click',async()=>{
 if(!window.confirm('Remove HealthScout’s saved public directory from this browser? Offline access will need a new download.'))return;
 try{const names=await caches.keys();await Promise.all(names.filter(n=>n.startsWith('healthscout-cache-')).map(n=>caches.delete(n)));const reg=await navigator.serviceWorker?.getRegistration('/');if(reg)await reg.unregister();removed=true;pack=null;$('results').replaceChildren();$('more').hidden=true;$('resultsStatus').textContent='Saved directory removed. Open HealthScout with a connection to prepare it again.';$('cacheStatus').textContent='Offline pack removed.';$('snapshot').textContent='No saved directory';clearLocation();}catch{$('cacheStatus').textContent='Could not remove saved data. Use your browser’s site-data settings.';}
});
(async()=>{
 try{const r=await fetch('/static/data/offline-hospitals.json');if(!r.ok)throw new Error('Saved directory unavailable');pack=api.validatePack(await r.json());
 [...new Set(pack.hospitals.map(h=>h.state))].sort().forEach(s=>{const o=el('option',s);o.value=s;$('state').append(o);});
 $('snapshot').textContent=pack.hospitals.length+' listings · source checks '+pack.source_checked_at;
 $('coverage').textContent=pack.coverage_note+' '+pack.location_attribution;render();
 }catch{$('snapshot').textContent='No saved directory available';$('resultsStatus').textContent='Connect and open HealthScout once to download the offline directory. Private records are never used as a fallback.';}
 await window.HealthScoutOffline.showReady();
})();
})();
