/* Pure public-directory search, shared by the offline UI and regression tests. */
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.OfflineDirectory=api;})(typeof window!=='undefined'?window:this,()=>{
'use strict';
const normalize=v=>String(v||'').normalize('NFKC').toLocaleLowerCase().trim();
function validLocation(lat,lon){return typeof lat==='number'&&Number.isFinite(lat)&&Math.abs(lat)<=90&&typeof lon==='number'&&Number.isFinite(lon)&&Math.abs(lon)<=180;}
function distance(a,b,c,d){if(!validLocation(a,b)||!validLocation(c,d))return null;const rad=n=>n*Math.PI/180;const x=Math.sin(rad(c-a)/2)**2+Math.cos(rad(a))*Math.cos(rad(c))*Math.sin(rad(d-b)/2)**2;return 6371*2*Math.asin(Math.sqrt(Math.min(1,Math.max(0,x))));}
function validatePack(pack){
 if(pack?.schema_version!==1||!Array.isArray(pack.hospitals)||typeof pack.source_checked_at!=='string')throw new Error('Saved directory format is unavailable. Reconnect to update it.');
 const seen=new Set();
 for(const h of pack.hospitals){if(typeof h.code!=='string'||!h.code.startsWith('OFF-')||seen.has(h.code)||!h.name||!h.city||!h.state||!safeURL(h.source_url))throw new Error('Saved directory could not be verified.');seen.add(h.code);}
 return pack;
}
function safeURL(value){try{const url=new URL(value);return url.protocol==='https:'&&!url.username&&!url.password?url.href:null;}catch{return null;}}
function search(rows,{query='',state='',location=null,radius=10}={}){
 const words=normalize(query).split(/\s+/).filter(Boolean),region=normalize(state);
 if(location&&(!validLocation(location.latitude,location.longitude)||!Number.isInteger(radius)||radius<2||radius>50))throw new Error('Choose a radius from 2 to 50 km.');
 return rows.filter(h=>(!region||normalize(h.state)===region)&&words.every(word=>normalize([h.name,h.city,h.state,h.address].join(' ')).includes(word)))
  .map(h=>({...h,distance_km:location?distance(location.latitude,location.longitude,h.latitude,h.longitude):null}))
  .filter(h=>!location||(h.distance_km!==null&&h.distance_km<=radius))
  .sort((a,b)=>location?a.distance_km-b.distance_km:a.name.localeCompare(b.name));
}
return{search,validatePack,distance,safeURL,validLocation};
});
