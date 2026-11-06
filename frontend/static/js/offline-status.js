/* Connection hints never decide whether a transaction succeeded. */
(function(){'use strict';
let checking=false;
async function probe(){
 if(checking)return;checking=true;
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),3500);
 let available=false;
 try{const r=await fetch('/health',{cache:'no-store',credentials:'omit',signal:controller.signal});available=r.ok&&(await r.json()).status==='ok';}catch{}finally{clearTimeout(timer);checking=false;}
 document.dispatchEvent(new CustomEvent('healthscout:connection',{detail:{available}}));
 const hint=document.getElementById('offlineConnectionHint');if(hint)hint.textContent=available?'':'Server unavailable · ';
 return available;
}
async function ready(){
 try{
 if(!('serviceWorker'in navigator))return false;
 const registration=await navigator.serviceWorker.getRegistration('/');
 const worker=navigator.serviceWorker.controller||registration?.active;
 if(!worker)return false;
 return await new Promise(resolve=>{const channel=new MessageChannel(),timer=setTimeout(()=>{channel.port1.close();resolve(false);},1800);channel.port1.onmessage=e=>{clearTimeout(timer);channel.port1.close();resolve(e.data?.ready===true);};worker.postMessage({type:'HEALTHSCOUT_OFFLINE_STATUS'},[channel.port2]);});
 }catch{return false;}
}
async function showReady(){const saved=await ready();document.dispatchEvent(new CustomEvent('healthscout:offline-ready',{detail:{ready:saved}}));const label=document.getElementById('offlineReadyLabel');if(label)label.textContent=saved?'Offline directory ready':'Offline directory';return saved;}
async function init(){
 if('serviceWorker'in navigator&&window.isSecureContext){try{
  const registration=await navigator.serviceWorker.register('/service-worker.js',{scope:'/'});
  if(registration.installing)registration.installing.addEventListener('statechange',()=>{if(registration.active)showReady();});
  navigator.serviceWorker.addEventListener('controllerchange',showReady);
 }catch{}}
 await showReady();probe();
}
window.HealthScoutOffline={probe,ready,showReady};
window.addEventListener('online',probe);window.addEventListener('offline',probe);
document.addEventListener('visibilitychange',()=>{if(!document.hidden){probe();showReady();}});
setInterval(()=>{if(!document.hidden)probe();},30000);
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init);else init();
})();
