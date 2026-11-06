/* User-requested searches use only HealthScout's local public catalogue. */
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.ScoutDiscovery=api;})(typeof window!=='undefined'?window:this,()=>{
'use strict';
function create({fetchJSON,geolocation,secure=true,onStatus=()=>{},onResults=()=>{},onChoices=()=>{},onError=()=>{},setTimer=setTimeout,clearTimer=clearTimeout}){
 let generation=0,controller=null,timer=null,watch=null;
 function stopWatch(){if(watch!==null){geolocation?.clearWatch(watch);watch=null;}}
 function cancel(){generation++;controller?.abort();controller=null;if(timer!==null)clearTimer(timer);timer=null;stopWatch();}
 function begin(state){cancel();controller=new AbortController();onStatus(state);return generation;}
 function fail(token,message){if(token!==generation)return;cancel();onError(message);}
 async function request(path,options,token){
  timer=setTimer(()=>fail(token,'Search timed out. Please try again.'),12000);
  try{return await fetchJSON(path,{...options,signal:controller.signal});}
  finally{if(token===generation){clearTimer(timer);timer=null;}}
 }
 async function load(place,token){
  onStatus('searching');
  const payload=await request('/api/v1/india/hospitals?'+new URLSearchParams({place_id:place.id,radius_km:10}),{},token);
  if(token===generation)onResults(payload,{kind:'city',name:place.name});
 }
 async function searchPlace(place){const token=begin('searching');try{await load(place,token);}catch(e){if(e.name!=='AbortError')fail(token,e.message||'Hospital search failed.');}}
 async function searchCity(city){
  const token=begin('searching');
  try{
   const data=await request('/api/v1/india/places?'+new URLSearchParams({city}),{},token);
   if(token!==generation)return;
   const places=Array.isArray(data.places)?data.places:[];
   const exact=places.filter(p=>p.name.normalize('NFKC').toLowerCase()===city.normalize('NFKC').toLowerCase());
   if(exact.length===1)await load(exact[0],token);
   else if(places.length===1)await load(places[0],token);
   else if(places.length)onChoices(places.slice(0,20));
   else fail(token,'No matching city found. Try another spelling.');
  }catch(e){if(e.name!=='AbortError')fail(token,e.message||'City search failed.');}
 }
 function locate(radius=10,verifiedOnly=true){
  if(!Number.isInteger(radius)||radius<2||radius>50)radius=10;
  const token=begin('locating');let captured=false;
  if(!secure||!geolocation){fail(token,'Live location needs browser location support and HTTPS or localhost.');return;}
  timer=setTimer(()=>fail(token,'Location timed out: your device did not return a location. Check Location Services or search a city. Offline location may be unavailable on this device.'),35000);
  const error=code=>fail(token,({1:'Location access is blocked. Allow it in your browser and device settings, or ask for a city.',2:'Your device could not find its location. Check Location Services or search a city. Some devices need internet for location.',3:'Location timed out: your device did not return a location. Check Location Services or search a city. Offline location may be unavailable on this device.'})[code]||'Location is unavailable. Ask for hospitals in a city.');
  try{
   watch=geolocation.watchPosition(async position=>{
    if(token!==generation||captured)return;captured=true;stopWatch();clearTimer(timer);timer=null;
    const {latitude,longitude,accuracy}=position.coords||{};
    if(!Number.isFinite(latitude)||!Number.isFinite(longitude)||Math.abs(latitude)>90||Math.abs(longitude)>180){error(2);return;}
    onStatus('searching');
    try{
     const payload=await request('/api/v1/india/nearby',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({latitude,longitude,radius_km:radius,verified_only:verifiedOnly})},token);
     if(token===generation)onResults(payload,{kind:'gps',latitude,longitude,accuracy:Number.isFinite(accuracy)?accuracy:null});
    }catch(e){if(e.name!=='AbortError')fail(token,e.message||'Nearby search failed.');}
   },e=>error(e.code),{enableHighAccuracy:true,timeout:30000,maximumAge:0});
   if(token!==generation||captured)stopWatch();
  }catch(_){error(2);}
 }
 return{searchCity,searchPlace,locate,cancel};
}
return{create};
});
