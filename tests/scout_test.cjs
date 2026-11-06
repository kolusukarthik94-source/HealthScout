const assert=require('node:assert/strict');
const guide=require('../frontend/static/js/scout-guide.js');
const speech=require('../frontend/static/js/scout-speech.js');
let checks=0;
function check(fn){fn();checks++;}
const questions=[['How do I book an appointment?','booking'],['How many beds are available?','beds'],['Where does your data come from?','source'],['Is this demo data?','source'],['Register my hospital','registration'],['Staff login','staff'],['Open home','home'],['Update bed availability','updates'],['Cancel my appointment','cancel'],['My booking status','tracking'],['Show reports','reports'],['Find nearest hospital','map'],['I have chest pain','emergency'],['Can you recommend medicine for fever?','medical'],['My password is Test123!','privacy'],['My phone is 9876543210','privacy'],['user@example.test','privacy'],['How does voice work?','voice'],['Log in','login'],['Nonsense xyzzy','fallback'],['నాకు బుకింగ్ కావాలి','booking'],['ఆసుపత్రి నమోదు','registration'],['అత్యవసర సహాయం','emergency'],['मुझे बुकिंग करनी है','booking'],['अस्पताल पंजीकरण','registration'],['पासवर्ड भूल गया','privacy']];
for(const [q,key] of questions)check(()=>assert.equal(guide.reply(q).topic,key,q));
for(const lang of ['en','te','hi'])check(()=>{const r=guide.reply('Where does your data come from?',{lang});assert.ok(r.text.length>50);assert.ok(r.actions.every(a=>guide.safeHref(a.href)));});
for(const [path,key] of [['/map','map'],['/emergency','emergency'],['/hospitals/1','booking'],['/my-bookings','tracking'],['/hospital-registration','registration'],['/admin/workspace','workspace'],['/analytics','reports'],['/login','login']])check(()=>assert.equal(guide.reply('Guide this page',{path}).topic,key));
check(()=>{const a=guide.reply('Find hospitals in Chennai').actions[0];assert.equal(new URL(a.href,'http://localhost').searchParams.get('city'),'chennai');});
check(()=>assert.equal(guide.reply('Find hospitals in 9876543210').topic,'privacy'));
for(const bad of ['javascript:alert(1)','https://evil.example','//evil.example/map','/admin/update-beds','/logout','/map#x'])check(()=>assert.equal(guide.safeHref(bad),null));
check(()=>assert.equal(guide.reply('<img src=x onerror=alert(1)>').topic,'fallback'));
function harness({secure=true,supported=true,tts=true,voices=[{name:'Samantha',lang:'en-IN',localService:true}],throws=false}={}){
 const instances=[],states=[],texts=[],errors=[],timers=new Map(),spoken=[];let next=0,cancels=0;
 class Recognition {constructor(){instances.push(this);}start(){if(throws)throw Error('blocked');this.onstart();}stop(){this.stopped=true;}abort(){this.aborted=true;} }
 class Utterance {constructor(text){this.text=text;}}
 const listeners=new Map();const synthesis={getVoices:()=>voices,speak:u=>spoken.push(u),cancel:()=>cancels++,addEventListener:(key,fn)=>listeners.set(key,fn),removeEventListener:(key,fn)=>{if(listeners.get(key)===fn)listeners.delete(key);}};
 const api=speech.create({Recognition:supported?Recognition:null,synthesis:tts?synthesis:null,Utterance,secure,onState:s=>states.push(s),onText:t=>texts.push(t),onError:e=>errors.push(e),setTimer:fn=>{timers.set(++next,fn);return next;},clearTimer:id=>timers.delete(id)});
 const result=(text,final=true)=>({results:[Object.assign([{transcript:text}],{isFinal:final})]});
 return {api,instances,states,texts,errors,timers,spoken,result,listeners,setVoices(v){voices=v;listeners.get('voiceschanged')?.();},get cancels(){return cancels;}};
}
check(()=>{const h=harness();assert.equal(h.instances.length,0,'No mic on initialization');h.api.start();h.api.start();assert.equal(h.instances.length,1);const r=h.instances[0];assert.equal(r.continuous,false);assert.equal(r.lang,'en-IN');r.onresult(h.result('How do I book?'));assert.equal(h.texts.length,0);r.onend();r.onend();assert.deepEqual(h.texts,['How do I book?']);assert.equal(h.timers.size,0);});
check(()=>{const h=harness();h.api.start('te-IN');const r=h.instances[0];assert.equal(r.lang,'te-IN');r.onresult(h.result('draft',false));r.onend();assert.equal(h.texts.length,0);assert.equal(h.errors[0],'no-speech');});
for(const code of ['not-allowed','audio-capture','network','language-not-supported','service-not-allowed'])check(()=>{const h=harness();h.api.start();const r=h.instances[0];r.onerror({error:code});r.onend();assert.deepEqual(h.errors,[code]);assert.equal(h.api.isListening(),false);assert.ok(r.aborted);h.api.start();assert.equal(h.instances.length,2,'Retry after error');});
check(()=>{const h=harness();h.api.start();const r=h.instances[0];h.api.stop();r.onresult(h.result('late command'));r.onend();assert.equal(h.texts.length,0);assert.ok(r.aborted);assert.equal(h.timers.size,0);});
check(()=>{const h=harness();h.api.start();const r=h.instances[0];[...h.timers.values()][0]();r.onresult(h.result('too late'));r.onend();assert.deepEqual(h.errors,['timeout']);assert.equal(h.texts.length,0);h.api.start();assert.equal(h.instances.length,2);});
check(()=>{const h=harness();h.api.start();const r=h.instances[0];r.onresult(h.result('Find hospitals'));[...h.timers.values()][0]();assert.deepEqual(h.texts,['Find hospitals']);assert.equal(h.errors.length,0);});
for(const options of [{secure:false},{supported:false},{throws:true}])check(()=>{const h=harness(options);assert.equal(h.api.start(),false);assert.equal(h.api.isListening(),false);assert.equal(h.errors.length,1);assert.equal(h.timers.size,0);});
check(()=>{const h=harness();h.api.start();const r=h.instances[0];h.api.speak('Open My bookings.');assert.ok(r.aborted);assert.equal(h.spoken[0].text,'Open My bookings.');h.spoken[0].onend();assert.equal(h.states.at(-1),'finished');assert.equal(h.timers.size,0);});
check(()=>{const h=harness();h.api.speak('First');const first=h.spoken[0];h.api.speak('Second');assert.equal(h.cancels,1);const count=h.states.length;first.onerror({error:'interrupted'});assert.equal(h.states.length,count);assert.equal(h.errors.length,0);h.api.stop();assert.equal(h.cancels,2);assert.equal(h.timers.size,0);});
check(()=>{const h=harness();h.api.speak('తెలుగు','te-IN');assert.equal(h.errors[0],'voice-missing');assert.equal(h.spoken.length,0);});
check(()=>{const h=harness({tts:false});h.api.speak('Hello');assert.equal(h.errors[0],'tts-unsupported');});
check(()=>{const h=harness({voices:[{name:'Lekha',lang:'hi-IN',localService:false},{name:'Lekha',lang:'hi-IN',localService:true}]});h.api.speak('नमस्ते','hi-IN');assert.equal(h.spoken[0].voice.localService,true);h.spoken[0].onerror({error:'synthesis-failed'});assert.equal(h.errors[0],'tts-failed');assert.equal(h.timers.size,0);});
check(()=>{const h=harness();h.api.speak('Read this');h.spoken[0].onstart();[...h.timers.values()][0]();assert.equal(h.errors[0],'tts-timeout');assert.equal(h.cancels,1);});

for(const name of ['MediMitra','Medi Mitra','MediMithra','మెడిమిత్ర','मेडिमित्र'])check(()=>assert.equal(guide.reply(`${name}, how do I book an appointment?`).topic,'booking'));
check(()=>assert.equal(guide.reply('Hey MediMitra!').topic,'identity'));
check(()=>assert.ok(guide.reply('What is your name?').text.includes('MediMitra')));
check(()=>assert.equal(guide.reply('Where do I see it?',{previousTopic:'booking'}).topic,'tracking'));
check(()=>assert.equal(guide.reply('thanks').topic,'gratitude'));
for(const key of ['welcome','booking','map','beds','reports','registration','staff','privacy','source'])check(()=>assert.ok(guide.topic(key).text.split(/\s+/).length<=40,key+' should be concise'));
check(()=>{const h=harness();h.api.start();assert.equal(h.states.at(-1),'starting');h.instances[0].onaudiostart();assert.equal(h.states.at(-1),'listening');h.api.stop();});
check(()=>{const h=harness();h.api.speak('Hello');assert.equal(h.states.at(-1),'preparing');h.spoken[0].onstart();assert.equal(h.states.at(-1),'speaking');h.spoken[0].onend();assert.equal(h.states.at(-1),'finished');});
check(()=>{const h=harness();h.api.speak('Hello');[...h.timers.values()][0]();assert.deepEqual(h.errors,['tts-start-failed']);assert.equal(h.cancels,1);});
check(()=>{const h=harness({voices:[]});h.api.speak('Hello');assert.equal(h.spoken.length,0);assert.equal(h.states.at(-1),'preparing');h.setVoices([{name:'Samantha',lang:'en-IN',localService:true}]);assert.equal(h.spoken.length,1);assert.equal(h.listeners.size,0);h.api.stop();assert.equal(h.timers.size,0);});
check(()=>{const h=harness({voices:[]});h.api.speak('Hello');h.api.stop();h.setVoices([{name:'Samantha',lang:'en-IN',localService:true}]);assert.equal(h.spoken.length,0);assert.equal(h.timers.size,0);assert.equal(h.listeners.size,0);});
check(()=>{const h=harness({voices:[]});h.api.speak('Hello');[...h.timers.values()][0]();assert.deepEqual(h.errors,['voice-missing']);assert.equal(h.listeners.size,0);});
check(()=>{const h=harness();h.api.speak('Hello');h.spoken[0].onerror({error:'not-allowed'});assert.deepEqual(h.errors,['tts-blocked']);});
check(()=>{const h=harness();h.api.start();h.instances[0].onresult(h.result('MediMitra, open map'));const finish=[...h.timers.values()][1];finish();assert.deepEqual(h.texts,['MediMitra, open map']);assert.ok(h.instances[0].aborted);assert.equal(h.timers.size,0);});
check(()=>{const h=harness();h.api.speak('Hello');const u=h.spoken[0];u.onstart();u.onend();const count=h.states.length;u.onstart();u.onerror({error:'synthesis-failed'});u.onend();assert.equal(h.states.length,count);assert.equal(h.timers.size,0);assert.equal(h.errors.length,0);});

for(const q of ['find hospitals nearby Vijayawada','Find a hospital nearby Vijayawada','can you find hospitals around Vijayawada please','please show me hospitals near Vijayawada','search for hospitals nearby in Vijayawada'])check(()=>{const r=guide.reply(q);assert.equal(r.topic,'map',q);assert.equal(new URL(r.actions[0].href,'http://localhost').searchParams.get('city'),'vijayawada');assert.ok(r.text.includes('Vijayawada'));assert.ok(r.text.includes('do not confirm bed availability'));assert.equal(r.request.city,'vijayawada');});
check(()=>assert.equal(guide.reply('find hospitals nearby me').request.kind,'location'));
check(()=>assert.equal(guide.reply('Find hospitals nearby my phone is 9876543210').topic,'privacy'));
check(()=>assert.equal(guide.reply('Find hospitals around chest pain').topic,'emergency'));
for(const lang of ['te','hi'])check(()=>{const r=guide.reply('find hospitals nearby Vijayawada',{lang});assert.equal(r.topic,'map');assert.ok(r.text.includes('Vijayawada'));assert.equal(guide.safeHref(r.actions[0].href),'/map?city=vijayawada');});


check(()=>assert.equal(guide.reply('find me some hospitals nearby chennai').request.city,'chennai'));
check(()=>assert.equal(guide.reply('MediMitra, find me some hospitals nearby chennai').request.city,'chennai'));
check(()=>assert.equal(guide.reply('use my live location').request.kind,'location'));
check(()=>assert.equal(guide.reply('nearest hospital chest pain').request,undefined));
check(()=>{const voices=[{name:'Alex',lang:'en-US',localService:true},{name:'Samantha',voiceURI:'sam',lang:'en-US',localService:true},{name:'Veena',voiceURI:'vee',lang:'en-IN',localService:true}];assert.equal(speech.chooseVoice(voices,'en-IN').name,'Veena');assert.equal(speech.chooseVoice(voices,'en-IN','sam').name,'Samantha');});


check(()=>{const voices=[{name:'Samantha',lang:'en-US',localService:true},{name:'Google UK English Female',lang:'en-GB',localService:false},{name:'Google UK English Male',lang:'en-GB',localService:false}];assert.equal(speech.chooseVoice(voices).name,'Google UK English Female');assert.equal(speech.eligibleVoices(voices).length,2);});
check(()=>assert.equal(speech.chooseVoice([{name:'Rishi',lang:'en-IN',localService:true}]),undefined));
check(()=>{const h=harness();h.api.speak('Hi');assert.equal(h.spoken[0].pitch,1.1);assert.equal(h.spoken[0].rate,.94);assert.equal(h.spoken[0].volume,.75);});
check(()=>assert.equal(guide.reply('show more hospitals').request.kind,'more'));
for(const [q,path] of [['open reports','/analytics'],['open my bookings','/my-bookings'],['open map','/map'],['go to home','/']])check(()=>assert.equal(guide.reply(q).request.href,path));
check(()=>assert.equal(guide.reply('delete my booking').request,undefined));

check(()=>{const h=harness({voices:[{name:'Geeta',lang:'te-IN',localService:true},{name:'Google UK English Female',lang:'en-GB',localService:false}]});h.api.speak('నమస్కారం','te-IN');assert.equal(h.spoken[0].voice.name,'Geeta');assert.equal(h.spoken[0].lang,'te-IN');assert.equal(h.spoken[0].rate,.86);assert.equal(h.spoken[0].pitch,1);});
check(()=>{const h=harness({voices:[{name:'Lekha',lang:'hi-IN',localService:true}]});h.api.speak('नमस्ते','hi-IN');assert.equal(h.spoken[0].voice.name,'Lekha');assert.equal(h.spoken[0].lang,'hi-IN');});
check(()=>assert.equal(guide.safeSpeech(guide.topic('welcome','en').text,'te'),guide.speechNotice('error','te')));
check(()=>assert.equal(speech.chooseVoice([{name:'Geeta',voiceURI:'compact-geeta',lang:'te-IN',localService:true},{name:'Geeta (Enhanced)',voiceURI:'premium-geeta',lang:'te-IN',localService:true}],'te-IN').voiceURI,'premium-geeta'));
console.log(`${checks} MediMitra conversation, privacy and speech lifecycle checks passed.`);
