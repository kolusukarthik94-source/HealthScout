/* MediMitra runs locally in this page. Navigation is always an explicit link click. */
(()=>{
'use strict';
const $=id=>document.getElementById(id),dialog=$('scout-dialog'),launcher=$('scout-launcher');
if(!dialog||!window.ScoutGuide||!window.ScoutSpeech||!window.ScoutDiscovery||typeof dialog.showModal!=='function')return;
const log=$('scout-conversation'),input=$('scout-question'),language=$('scout-language'),mic=$('scout-mic'),read=$('scout-read'),stop=$('scout-stop'),status=$('scout-status'),autoRead=$('scout-auto-read');
const locationButton=$('scout-location'),review=$('scout-transcript-review'),consent=$('scout-voice-consent');
let voiceAllowed=false;
const langs={en:'en-IN',te:'te-IN',hi:'hi-IN'};let lastReply='',lastTopic=null,lastCity='',speechState='idle';
const labels={en:{ready:'Ready when you are.',preparing:'Getting my voice ready…',finished:'Reply finished.',listening:'Listening… Ask one short question.',starting:'Opening mic… Allow access if asked.',speaking:'Speaking…',mic:'Talk',stopMic:'Stop mic',question:'Message MediMitra',placeholder:'Ask MediMitra…',ask:'Send question',read:'Listen',stop:'Stop audio',clear:'Clear',context:'Show me around',search:'Find a hospital',booking:'Book a visit',you:'You',guide:'MediMitra',readToggle:'Speak replies'},te:{preparing:'వాయిస్ సిద్ధమవుతోంది…',finished:'సమాధానం పూర్తయింది.',ready:'ప్రశ్న టైప్ చేయండి లేదా మైక్ వాడండి.',listening:'వింటున్నాను… చిన్న ప్రశ్న అడగండి.',starting:'మైక్ ప్రారంభమవుతోంది… బ్రౌజర్ అడిగితే అనుమతించండి.',speaking:'MediMitra సమాధానం చదువుతోంది…',mic:'మాట్లాడండి',stopMic:'మైక్ ఆపు',question:'HealthScout వాడకం గురించి అడగండి',placeholder:'పడకల నివేదిక ఎలా చూడాలి?',ask:'ప్రశ్న పంపండి',read:'సమాధానం వినండి',stop:'ఆడియో ఆపు',clear:'క్లియర్',context:'ఈ పేజీ గైడ్',search:'ఆసుపత్రి వెతకండి',booking:'బుకింగ్ సహాయం',you:'మీరు',guide:'MediMitra',readToggle:'సమాధానం వినిపించు'},hi:{preparing:'आवाज़ तैयार हो रही है…',finished:'उत्तर पूरा हुआ।',ready:'प्रश्न लिखें या माइक इस्तेमाल करें।',listening:'सुन रहा हूँ… छोटा प्रश्न पूछें।',starting:'माइक शुरू हो रहा है… ब्राउज़र पूछे तो अनुमति दें।',speaking:'MediMitra का उत्तर पढ़ रहा हूँ…',mic:'बोलें',stopMic:'माइक रोकें',question:'HealthScout के इस्तेमाल के बारे में पूछें',placeholder:'बेड रिपोर्ट कैसे देखें?',ask:'प्रश्न भेजें',read:'उत्तर सुनें',stop:'ऑडियो रोकें',clear:'साफ़ करें',context:'इस पेज का गाइड',search:'अस्पताल खोजें',booking:'बुकिंग में मदद',you:'आप',guide:'MediMitra',readToggle:'उत्तर बोलकर सुनाएँ'}};
const errors={
unsupported:['Voice input is unavailable in this browser. Try a browser with speech recognition, or type below.','ఈ బ్రౌజర్‌లో వాయిస్ ఇన్‌పుట్ లేదు. వేరే బ్రౌజర్ లేదా టైపింగ్ వాడండి.','इस ब्राउज़र में वॉयस इनपुट नहीं है। दूसरा समर्थित ब्राउज़र चुनें या टाइप करें।'],
insecure:['Microphone needs HTTPS or localhost. Type your question here.','మైక్‌కు HTTPS లేదా localhost అవసరం. ప్రశ్న టైప్ చేయండి.','माइक के लिए HTTPS या localhost चाहिए। प्रश्न टाइप करें।'],
'not-allowed':['Microphone access was blocked. Allow it in browser site settings, then retry, or type.','మైక్ అనుమతి లేదు. బ్రౌజర్ సెట్టింగ్స్‌లో అనుమతించి మళ్లీ ప్రయత్నించండి లేదా టైప్ చేయండి.','माइक की अनुमति नहीं मिली। साइट सेटिंग में अनुमति देकर फिर कोशिश करें या टाइप करें।'],
'service-not-allowed':['The browser’s speech service is unavailable. Try another supported browser or type.','బ్రౌజర్ వాయిస్ సేవ అందుబాటులో లేదు. వేరే బ్రౌజర్ లేదా టైపింగ్ వాడండి.','ब्राउज़र की स्पीच सेवा उपलब्ध नहीं है। दूसरा ब्राउज़र चुनें या टाइप करें।'],
'audio-capture':['No microphone was found. Connect one or type your question.','మైక్ కనిపించలేదు. కనెక్ట్ చేయండి లేదా టైప్ చేయండి.','माइक नहीं मिला। माइक जोड़ें या प्रश्न टाइप करें।'],
'no-speech':['No speech was recognised. Try again with a short question, or type.','మాటలు గుర్తించలేదు. చిన్న ప్రశ్నతో మళ్లీ ప్రయత్నించండి లేదా టైప్ చేయండి.','बोली नहीं पहचानी गई। छोटा प्रश्न फिर बोलें या टाइप करें।'],
network:['Speech service could not connect. Check internet, or open HealthScout in Chrome and allow its microphone. You can still type.','వాయిస్ సేవ కనెక్ట్ కాలేదు. ఇంటర్నెట్ చూడండి లేదా టైప్ చేయండి; డ్రాఫ్ట్ అలాగే ఉంది.','स्पीच सेवा से कनेक्शन नहीं हुआ। इंटरनेट जाँचें या टाइप करें; ड्राफ्ट सुरक्षित है।'],
'timeout':['Listening stopped after 30 seconds. Try again or type.','30 సెకన్ల తర్వాత వినడం ఆగింది. మళ్లీ ప్రయత్నించండి లేదా టైప్ చేయండి.','30 सेकंड बाद सुनना बंद हुआ। फिर कोशिश करें या टाइप करें।'],
'language-not-supported':['The speech service does not support this language. Choose another or type.','వాయిస్ సేవ ఈ భాషను మద్దతు ఇవ్వదు. వేరే భాష లేదా టైపింగ్ వాడండి.','स्पीच सेवा यह भाषा समर्थित नहीं करती। दूसरी भाषा चुनें या टाइप करें।'],
'voice-missing':['No suitable female voice is available for this language. Read the reply or choose another language.','ఈ భాష వాయిస్ అందుబాటులో లేదు. వేరే భాష ఎంచుకోండి, సిస్టమ్ వాయిస్ జోడించండి లేదా సమాధానం చదవండి.','इस भाषा की आवाज़ उपलब्ध नहीं है। दूसरी भाषा चुनें, सिस्टम आवाज़ जोड़ें या उत्तर पढ़ें।'],
'tts-unsupported':['Spoken replies are unavailable in this browser. The text reply is ready to read.','ఈ బ్రౌజర్‌లో మాటల సమాధానం లేదు. టెక్స్ట్ చదవవచ్చు.','इस ब्राउज़र में बोला गया उत्तर उपलब्ध नहीं है। टेक्स्ट पढ़ सकते हैं।'],
'tts-failed':['The reply could not be spoken. Tap Listen again or read the text.','సమాధానం వినిపించలేదు. మళ్లీ వినండి లేదా టెక్స్ట్ చదవండి.','उत्तर बोला नहीं जा सका। फिर सुनें या टेक्स्ट पढ़ें।'],
'tts-start-failed':['Audio did not start. Tap Listen to retry; check your browser’s sound settings.','ఆడియో ప్రారంభం కాలేదు. మళ్లీ వినండి; బ్రౌజర్ సౌండ్ సెట్టింగ్స్ చూడండి.','ऑडियो शुरू नहीं हुआ। फिर सुनें; ब्राउज़र की ध्वनि सेटिंग जाँचें।'],
 'tts-blocked':['Tap Listen to allow a spoken reply.','సమాధానం వినడానికి వినండి నొక్కండి.','उत्तर सुनने के लिए Listen दबाएँ।'],
 'tts-timeout':['Audio stopped. Tap Listen to try again.','ఆడియో ఆగింది. మళ్లీ వినడానికి బటన్ నొక్కండి.','ऑडियो बंद हुआ। फिर सुनने के लिए बटन दबाएँ।'],
'start-failed':['Voice input could not start. Retry or type your question.','వాయిస్ ప్రారంభం కాలేదు. మళ్లీ ప్రయత్నించండి లేదా టైప్ చేయండి.','वॉयस शुरू नहीं हुआ। फिर कोशिश करें या टाइप करें।']};
const privacy={
en:['App guide · No saved chats · Review before Send.','Voice & privacy','Typed questions stay in this page; only a city search or requested location goes to HealthScout. The same soft female voice is kept. If it uses an online service, only fixed app guidance is sent—not your messages or hospital results. Optional microphone recognition may send audio to your browser’s provider after you allow it. Review the words before Send. Keep personal and medical details out. Closing or clearing erases the chat and stops audio.'],
te:['యాప్ గైడ్ · చాట్ సేవ్ కాదు · పంపే ముందు చూడండి.','వాయిస్ & గోప్యత','టైప్ చేసిన ప్రశ్నలు ఇక్కడే ఉంటాయి. నగరం లేదా కోరిన స్థానం మాత్రమే HealthScoutకు వెళుతుంది. అదే మృదువైన వాయిస్ ఉంటుంది. ఆన్‌లైన్ వాయిస్‌కు సిద్ధంగా ఉన్న యాప్ సూచనలు మాత్రమే వెళతాయి; మీ సందేశాలు కాదు. అనుమతితో మైక్ ఆడియో బ్రౌజర్ సేవకు వెళ్లవచ్చు. పంపే ముందు పదాలు చూడండి. వ్యక్తిగత, వైద్య వివరాలు ఇవ్వవద్దు. మూసివేస్తే చాట్, ఆడియో ఆగుతాయి.'],
hi:['ऐप गाइड · चैट सेव नहीं · भेजने से पहले जाँचें।','वॉयस और गोपनीयता','लिखे सवाल यहीं रहते हैं। शहर या माँगी गई जगह ही HealthScout को जाती है। वही नरम आवाज़ बनी रहती है। ऑनलाइन आवाज़ को केवल तय ऐप निर्देश मिलते हैं, आपके संदेश नहीं। अनुमति पर माइक ऑडियो ब्राउज़र की सेवा को जा सकता है। भेजने से पहले शब्द जाँचें। निजी या मेडिकल विवरण न दें। बंद करने पर चैट और ऑडियो मिटते हैं।']};
function t(){return labels[language.value]||labels.en;}
function showStatus(message,error=false){status.textContent=message;status.classList.toggle('is-error',error);}
function setState(state){speechState=state;const listening=['starting','listening'].includes(state);dialog.classList.toggle('is-listening',listening);mic.setAttribute('aria-pressed',String(listening));mic.querySelector('span').textContent=listening?t().stopMic:t().mic;stop.hidden=!['preparing','speaking'].includes(state);dialog.classList.toggle('is-speaking',state==='speaking');showStatus(state==='idle'?t().ready:t()[state]);}
function error(code){const i=language.value==='te'?1:language.value==='hi'?2:0;showStatus((errors[code]||errors['start-failed'])[i],true);}
const speech=ScoutSpeech.create({Recognition:window.SpeechRecognition||window.webkitSpeechRecognition,synthesis:window.speechSynthesis,Utterance:window.SpeechSynthesisUtterance,secure:window.isSecureContext,onState:setState,onError:error,onText:reviewTranscript});
function speakReply(text,lang){return speech.speak(ScoutGuide.safeSpeech(text,language.value),lang);}
function append(text,who,actions=[]){const article=document.createElement('article');article.className='scout-message'+(who==='user'?' is-user':'');const label=document.createElement('span');label.textContent=who==='user'?t().you:t().guide;const p=document.createElement('p');p.className='hs-prose hs-prose-sm';p.textContent=text;article.append(label,p);if(actions.length){const buttons=document.createElement('div');buttons.className='scout-message-actions';for(const action of actions){const href=ScoutGuide.safeHref(action.href);if(!href)continue;const a=document.createElement('a');a.href=href;a.textContent=action.label+' →';a.addEventListener('click',()=>{speech.stop();});buttons.append(a);}article.append(buttons);}log.append(article);while(log.children.length>10)log.firstElementChild.remove();log.scrollTop=log.scrollHeight;return article;}

function local(en,te,hi){return language.value==='te'?te:language.value==='hi'?hi:en;}
function discoveryStatus(state){locationButton.disabled=true;showStatus(state==='locating'?local('Getting your live location… Allow location if asked.','మీ ప్రస్తుత స్థానం తెలుసుకుంటున్నాను… అనుమతించండి.','आपकी वर्तमान जगह खोज रही हूँ… अनुमति दें।'):local('Finding hospitals…','ఆసుపత్రులు వెతుకుతున్నాను…','अस्पताल खोज रही हूँ…'));}
function discoveryDone(){locationButton.disabled=false;}
function link(label,href){const a=document.createElement('a');a.textContent=label;a.href=href;a.target='_blank';a.rel='noopener noreferrer';return a;}
function renderHospitals(data,origin){
 discoveryDone();if(!dialog.open)return;lastCity=origin.kind==='city'?origin.name:'';
 const rows=Array.isArray(data.hospitals)?data.hospitals:[],where=origin.kind==='gps'?local('your location','మీ స్థానం','आपकी जगह'):origin.name;
 const intro=rows.length?local(`Hospitals near ${where}, within 10 km. Beds unverified.`,`${where} చుట్టూ 10 కి.మీ.లో ${data.total_matches||rows.length} ఆసుపత్రుల స్థానాలు దొరికాయి. పడకలు నిర్ధారించబడలేదు.`,`${where} के 10 किमी में ${data.total_matches||rows.length} अस्पताल मिले। बेड की उपलब्धता सत्यापित नहीं है।`):local(`No reviewed listings within 10 km of ${where}. Try a wider search on India Map.`, '10 కి.మీ.లో ఆసుపత్రుల జాబితా దొరకలేదు. సమీప నగరం ప్రయత్నించండి.','10 किमी में अस्पताल नहीं मिले। पास का शहर खोजें।');
 const card=append(intro,'scout');lastReply=ScoutGuide.speechNotice(rows.length?'results':'empty',language.value);lastTopic='map';read.disabled=!speech.canSpeak;
 const list=document.createElement('div');list.className='mitra-hospital-list';card.append(list);let shown=0;
 function more(){
  const start=shown;shown=Math.min(shown+3,rows.length);
  for(const row of rows.slice(start,shown)){
   const item=document.createElement('section');item.className='mitra-hospital-card';
   const name=document.createElement('strong');name.textContent=row.name;
   const distance=document.createElement('p');distance.textContent=`${Number(row.distance_km).toFixed(1)} km straight-line · `+(origin.kind==='gps'?'from your location':'from city centre');
   const address=document.createElement('p');address.textContent=row.address||'Address not listed';
   const actions=document.createElement('div');actions.className='scout-message-actions';
   if(/^\/hospitals\/[1-9][0-9]*$/.test(row.detail_url||''))actions.append(link('Hospital details',row.detail_url));
   if(row.directory_source?.source_url?.startsWith('https://'))actions.append(link('Official source ↗',row.directory_source.source_url));
   if(Number.isFinite(row.latitude)&&Number.isFinite(row.longitude))actions.append(link('Directions ↗','https://www.google.com/maps/dir/?'+new URLSearchParams({api:1,destination:`${row.latitude},${row.longitude}`})));
   if(/^(node|way|relation)\/[1-9][0-9]*$/.test(row.id))actions.append(link('Source ↗','https://www.openstreetmap.org/'+row.id));
   if(row.phone&&/^\+?\d{6,15}$/.test(row.phone))actions.append(link('Call','tel:'+row.phone));
   item.append(name,distance,address,actions);window.HealthScoutRouting?.attach(item,origin.kind==='gps'?origin:{...data.place,kind:'city'},row,document);list.append(item);
  }
  moreButton.hidden=shown>=rows.length;
 }
 const moreButton=document.createElement('button');moreButton.type='button';moreButton.className='mitra-more';moreButton.textContent=local('Show more','మరిన్ని','और दिखाएँ');moreButton.addEventListener('click',more);card.append(moreButton);more();
 const source=document.createElement('p');source.className='mitra-source';source.textContent=data.verified_only?'Official sources / HealthScout review · See each hospital’s source. Beds need a current staff report.':`Public map listings · Snapshot: ${String(data.snapshot_date||'unknown').slice(0,10)}. Locations only.`;if(data.truncated)source.textContent+=` Nearest ${rows.length} of ${data.total_matches} listings.`;
 if(origin.kind==='gps'&&origin.accuracy!==null)source.textContent+=` Device accuracy: ±${Math.round(origin.accuracy)} m. Distances are straight-line.`;
 card.append(source);card.scrollIntoView({block:'start',behavior:'auto'});showStatus(t().ready);
 if(autoRead.checked)speakReply(lastReply,langs[language.value]);
}
const discovery=ScoutDiscovery.create({secure:window.isSecureContext,geolocation:navigator.geolocation,
 fetchJSON:async(path,options)=>{const response=await fetch(path,{credentials:'omit',cache:'no-store',...options});const data=await response.json();if(!response.ok)throw new Error(typeof data.detail==='string'?data.detail:'Search failed. Please try again.');return data;},
 onStatus:discoveryStatus,onResults:renderHospitals,
 onChoices:places=>{discoveryDone();const card=append(local('Which city did you mean?','ఏ నగరం కావాలి?','कौन सा शहर?'),'scout');const choices=document.createElement('div');choices.className='scout-message-actions';for(const place of places){const b=document.createElement('button');b.type='button';b.textContent=[place.name,place.state].filter(Boolean).join(', ');b.addEventListener('click',()=>{if(!dialog.open)return;speech.stop();discovery.searchPlace(place);});choices.append(b);}card.append(choices);log.scrollTop=log.scrollHeight;showStatus(t().ready);},
 onError:message=>{discoveryDone();if(dialog.open){lastReply=ScoutGuide.speechNotice('error',language.value);read.disabled=!speech.canSpeak;append(message,'scout');showStatus(message,true);}}
});
function cancelDiscovery(){discovery.cancel();discoveryDone();}
function runRequest(request){
 if(request.kind==='more'){
  const more=[...log.querySelectorAll('.mitra-more:not([hidden])')].at(-1);
  if(more){const card=more.closest('.scout-message'),before=card.querySelectorAll('.mitra-hospital-card').length;more.click();card.querySelectorAll('.mitra-hospital-card')[before]?.scrollIntoView({block:'start'});lastReply=local('Here are more hospitals.','మరిన్ని ఆసుపత్రులు ఇవిగో.','ये रहे और अस्पताल।');if(autoRead.checked)speakReply(lastReply,langs[language.value]);}
  else answer({topic:'map',text:local('No more results. Search another city.','మరిన్ని ఫలితాలు లేవు. మరో నగరం వెతకండి.','और परिणाम नहीं हैं। दूसरा शहर खोजें।'),actions:[]},{speak:true});
  return;
 }
 if(request.kind==='navigate'){
  let href=ScoutGuide.safeHref(request.href);if(href==='/map'&&lastCity)href+='?'+new URLSearchParams({city:lastCity});
  if(href){speech.stop();cancelDiscovery();window.location.assign(href);}return;
 }
 lastReply='';read.disabled=true;
 if(request.kind==='city')discovery.searchCity(request.city);else if(request.kind==='location')discovery.locate();
}
function answer(result,{speak=false}={}){lastReply=result.text;lastTopic=result.topic;append(result.text,'scout',result.actions);read.disabled=!speech.canSpeak;showStatus(t().ready);if(speak&&autoRead.checked)speakReply(lastReply,langs[language.value]);}
function ask(text){const q=String(text).trim();if(!q)return;speech.stop();cancelDiscovery();review.hidden=true;consent.hidden=true;const result=ScoutGuide.reply(q,{lang:language.value,path:window.location.pathname,previousTopic:lastTopic});if(!['privacy','medical','emergency'].includes(result.topic))append(q.slice(0,240),'user');input.value='';if(result.request){lastTopic=result.topic;runRequest(result.request);}else answer(result,{speak:true});}
function reset(){voiceAllowed=false;review.hidden=true;consent.hidden=true;speech.stop();cancelDiscovery();log.replaceChildren();input.value='';lastReply='';lastTopic=null;lastCity='';answer(ScoutGuide.topic('welcome',language.value));if(!speech.supported)error(window.isSecureContext?'unsupported':'insecure');}
function applyLanguage(){const copy=t();$('scout-review-note').textContent=local('Check the words above, then tap Send.','పైన పదాలను చూసి పంపండి.','ऊपर के शब्द जाँचें, फिर भेजें।');$('scout-discard').textContent=local('Discard','తొలగించు','हटाएँ');$('scout-consent-notice').textContent=local('Your browser may send microphone audio to its speech provider. Avoid personal or medical details.','మైక్ ఆడియో బ్రౌజర్ వాయిస్ సేవకు వెళ్లవచ్చు. వ్యక్తిగత, వైద్య వివరాలు ఇవ్వవద్దు.','ब्राउज़र माइक ऑडियो अपनी स्पीच सेवा को भेज सकता है। निजी या मेडिकल विवरण न दें।');$('scout-allow-voice').textContent=local('Allow voice this chat','ఈ చాట్‌కు వాయిస్ అనుమతి','इस चैट में वॉयस की अनुमति');$('scout-keep-typing').textContent=local('Keep typing','టైప్ చేస్తాను','टाइप करें');const notice=privacy[language.value]||privacy.en;['scout-privacy-note','scout-privacy-title','scout-privacy-detail'].forEach((id,i)=>$(id).textContent=notice[i]);document.querySelector('label[for="scout-question"]').textContent=copy.question;input.placeholder=copy.placeholder;$('scout-send').setAttribute('aria-label',copy.ask);read.textContent=copy.read;stop.textContent=copy.stop;$('scout-clear').textContent=copy.clear;mic.querySelector('span').textContent=copy.mic;document.querySelector('.scout-read-toggle').lastChild.textContent=copy.readToggle;dialog.querySelectorAll('[data-scout-topic]').forEach(b=>{b.textContent=copy[b.dataset.scoutTopic];});log.lang=language.value;locationButton.textContent=local('⌖ Use my live location','⌖ నా ప్రస్తుత స్థానం','⌖ मेरी वर्तमान जगह');reset();}
launcher.hidden=false;mic.disabled=!speech.supported;autoRead.disabled=!speech.canSpeak;
launcher.addEventListener('click',()=>{if(dialog.open)return;const pageLang=$('languageSelect')?.value;if(langs[pageLang])language.value=pageLang;applyLanguage();dialog.showModal();launcher.setAttribute('aria-expanded','true');$('scout-close').focus();if(autoRead.checked)speakReply(lastReply,langs[language.value]);});
$('scout-close').addEventListener('click',()=>dialog.close());
dialog.addEventListener('close',()=>{voiceAllowed=false;review.hidden=true;consent.hidden=true;speech.stop();cancelDiscovery();log.replaceChildren();input.value='';lastReply='';lastTopic=null;lastCity='';launcher.setAttribute('aria-expanded','false');launcher.focus();});
$('scout-form').addEventListener('submit',event=>{event.preventDefault();ask(input.value);});
dialog.querySelectorAll('[data-scout-topic]').forEach(button=>button.addEventListener('click',()=>{speech.stop();cancelDiscovery();const key=button.dataset.scoutTopic;append(button.textContent,'user');answer(ScoutGuide.topic(key==='context'?ScoutGuide.context(window.location.pathname):key,language.value),{speak:true});}));
function reviewTranscript(text){
 if(!dialog.open)return;
 if(ScoutGuide.isSensitive(text)){input.value='';review.hidden=true;answer(ScoutGuide.topic('privacy',language.value));return;}
 input.value=text;review.hidden=false;input.focus();
 showStatus(local('Check the words, then tap Send.','పదాలను చూసి పంపండి.','शब्द जाँचें, फिर भेजें।'));
}
function startVoice(){consent.hidden=true;review.hidden=true;cancelDiscovery();speech.start(langs[language.value]);}
mic.addEventListener('click',()=>{
 if(speech.isListening()){speech.stopListening();showStatus(t().ready);return;}
 if(!voiceAllowed){speech.stop();consent.hidden=false;$('scout-allow-voice').focus();return;}
 startVoice();
});
$('scout-allow-voice').addEventListener('click',()=>{voiceAllowed=true;startVoice();});
$('scout-keep-typing').addEventListener('click',()=>{consent.hidden=true;input.focus();});
$('scout-discard').addEventListener('click',()=>{speech.stop();input.value='';review.hidden=true;showStatus(t().ready);input.focus();});
read.addEventListener('click',()=>{if(lastReply)speakReply(lastReply,langs[language.value]);});
stop.addEventListener('click',()=>{speech.stopSpeaking();showStatus(t().ready);read.focus();});
autoRead.addEventListener('change',()=>{if(!autoRead.checked){speech.stopSpeaking();showStatus(t().ready);}});
$('scout-clear').addEventListener('click',()=>{reset();input.focus();});function greetInSelectedLanguage(){applyLanguage();if(dialog.open&&autoRead.checked)speakReply(lastReply,langs[language.value]);}
language.addEventListener('change',()=>{
 const pageLanguage=$('languageSelect');
 if(pageLanguage&&pageLanguage.value!==language.value){pageLanguage.value=language.value;pageLanguage.dispatchEvent(new Event('change',{bubbles:true}));}
 greetInSelectedLanguage();
});
document.addEventListener('healthscout:language',()=>{
 const selected=$('languageSelect')?.value;
 if(langs[selected]&&selected!==language.value){language.value=selected;greetInSelectedLanguage();}
});
window.addEventListener('pagehide',()=>{voiceAllowed=false;review.hidden=true;consent.hidden=true;speech.stop();cancelDiscovery();log.replaceChildren();input.value='';lastReply='';lastTopic=null;lastCity='';});
document.addEventListener('visibilitychange',()=>{if(document.hidden){speech.stop();cancelDiscovery();showStatus(t().ready);}});
locationButton.addEventListener('click',()=>{speech.stop();append(local('Find hospitals near me','నా దగ్గర ఆసుపత్రులు','मेरे पास अस्पताल'),'user');discovery.locate();});
document.querySelectorAll('[data-mitra-location]').forEach(button=>button.addEventListener('click',()=>{if(!dialog.open)launcher.click();speech.stop();discovery.locate();}));
// Address MediMitra after tapping Talk; there is no always-listening wake word.
// No microphone restart, saved transcript or patient DOM scraping. Spoken drafts need Send before any action.
})();
