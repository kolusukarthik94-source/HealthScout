/* Browser speech lifecycle: explicit capture, real playback events and cancellable voice loading. */
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.ScoutSpeech=api;})(typeof window!=='undefined'?window:this,()=>{
'use strict';
function eligibleVoices(voices,lang='en-IN'){
 const prefix=lang.toLowerCase().split('-')[0];
 // The browser has no gender property. Restrict defaults/choices to known
 // female voice names instead of silently falling back to a male voice.
 const female=/female|samantha|veena|karen|moira|tessa|victoria|susan|zira|heera|neerja|swara|lekha|geeta|^flo\b|^kathy\b|^shelley\b|^sandy\b/i;
 return voices.filter(v=>v.lang.toLowerCase().replace('_','-').split('-')[0]===prefix&&female.test(v.name||''));
}
function chooseVoice(voices,lang='en-IN',selected=''){
 const matches=eligibleVoices(voices,lang);
 const explicit=matches.find(v=>(v.voiceURI||v.name)===selected);if(explicit)return explicit;
 const rank=v=>Number(lang.toLowerCase().startsWith('te')&&/enhanced|premium/i.test((v.name||'')+' '+(v.voiceURI||'')))*2000+Number(/google uk english female/i.test(v.name))*1000+Number(/^flo.*united states/i.test(v.name))*200+Number(/^flo/i.test(v.name))*150+Number(v.lang.toLowerCase()===lang.toLowerCase())*10+Number(v.localService);
 return matches.sort((a,b)=>rank(b)-rank(a))[0];
}
function create({Recognition,synthesis,Utterance,secure=true,onState=()=>{},onText=()=>{},onError=()=>{},setTimer=setTimeout,clearTimer=clearTimeout}){
 let recognizer=null,recognitionToken=0,recognitionTimer=null,resultTimer=null;
 let speechToken=0,speechTimer=null,voiceTimer=null,voiceListener=null,currentUtterance=null,waiting=false;
 const supported=Boolean(Recognition)&&secure,canSpeak=Boolean(synthesis&&Utterance);
 function clearRecognitionTimers(){if(recognitionTimer!==null)clearTimer(recognitionTimer);if(resultTimer!==null)clearTimer(resultTimer);recognitionTimer=resultTimer=null;}
 function clearVoiceWait(){if(voiceTimer!==null)clearTimer(voiceTimer);voiceTimer=null;if(voiceListener){synthesis.removeEventListener?.('voiceschanged',voiceListener);voiceListener=null;}waiting=false;}
 function stopListening(){recognitionToken++;clearRecognitionTimers();const old=recognizer;recognizer=null;if(old){try{old.abort();}catch(_){}onState('idle');}}
 function stopSpeaking(){const active=Boolean(currentUtterance||waiting);speechToken++;clearVoiceWait();if(speechTimer!==null)clearTimer(speechTimer);speechTimer=null;if(currentUtterance){currentUtterance=null;try{synthesis.cancel();}catch(_){}}if(active)onState('idle');}
 function start(lang='en-IN'){
  if(recognizer)return false;
  if(!supported){onError(secure?'unsupported':'insecure');return false;}
  stopSpeaking();const token=++recognitionToken;let finalText='',failed=false;
  function live(){return token===recognitionToken&&recognizer!==null;}
  function finish(){if(!live())return;clearRecognitionTimers();const old=recognizer;recognizer=null;try{old.abort();}catch(_){}onState('idle');if(finalText&&!failed)onText(finalText);else if(!failed)onError('no-speech');}
  try {
   const rec=new Recognition();recognizer=rec;rec.lang=lang;rec.continuous=false;rec.interimResults=false;rec.maxAlternatives=1;
   // Service start is not proof that audio capture has begun.
   rec.onaudiostart=()=>{if(live())onState('listening');};
   rec.onstart=()=>{};
   rec.onresult=event=>{
    if(!live())return;let text='';
    for(let i=0;i<event.results.length;i++){const result=event.results[i];if(result.isFinal&&result[0])text+=result[0].transcript+' ';}
    finalText=text.trim().slice(0,240);
    if(finalText){if(resultTimer!==null)clearTimer(resultTimer);resultTimer=setTimer(finish,1500);try{rec.stop();}catch(_){finish();}}
   };
   rec.onerror=event=>{if(!live())return;if(event.error==='aborted'&&finalText){finish();return;}failed=true;finish();onError(event.error||'network');};
   rec.onend=finish;onState('starting');
   recognitionTimer=setTimer(()=>{if(!live())return;failed=!finalText;finish();if(failed)onError('timeout');},30000);
   rec.start();return true;
  } catch(_){clearRecognitionTimers();const old=recognizer;recognizer=null;recognitionToken++;try{old?.abort();}catch(_){}onState('idle');onError('start-failed');return false;}
 }
 function speak(text,lang='en-IN',selectedVoice=''){
  stopListening();stopSpeaking();if(!canSpeak){onError('tts-unsupported');return false;}
  const content=String(text).trim().slice(0,1800);if(!content)return false;
  const token=++speechToken,prefix=lang.toLowerCase().split('-')[0];
  function getVoice(){const voices=synthesis.getVoices();return{voice:chooseVoice(voices,lang,selectedVoice),count:voices.length};}
  function fail(code){if(token!==speechToken)return;stopSpeaking();onError(code);}
  function play(voice){
   if(token!==speechToken)return;clearVoiceWait();
   try {
    const utterance=new Utterance(content);currentUtterance=utterance;utterance.lang=lang;utterance.voice=voice;// Telugu is clearer at a slower, natural pitch. Keep the requested English delivery unchanged.
    utterance.rate=prefix==='te'?.86:.94;utterance.pitch=prefix==='te'?1:1.1;utterance.volume=.75;
    function live(){return token===speechToken&&currentUtterance===utterance;}
    function finish(state='idle'){if(!live())return;if(speechTimer!==null)clearTimer(speechTimer);speechTimer=null;currentUtterance=null;onState(state);}
    utterance.onstart=()=>{if(!live())return;if(speechTimer!==null)clearTimer(speechTimer);onState('speaking');speechTimer=setTimer(()=>fail('tts-timeout'),90000);};
    utterance.onend=()=>finish('finished');
    utterance.onerror=event=>{if(!live())return;finish();if(!['canceled','interrupted'].includes(event.error))onError(event.error==='not-allowed'?'tts-blocked':'tts-failed');};
    // A queued utterance is not yet audible. Detect browsers that never start it.
    onState('preparing');speechTimer=setTimer(()=>fail('tts-start-failed'),8000);synthesis.speak(utterance);
   } catch(_){fail('tts-failed');}
  }
  try {
   const available=getVoice();
   if(available.voice){play(available.voice);return true;}
   if(available.count){onError('voice-missing');return false;}
   waiting=true;onState('preparing');
   voiceListener=()=>{if(token!==speechToken||!waiting)return;try{const next=getVoice();if(next.voice)play(next.voice);}catch(_){fail('tts-failed');}};
   synthesis.addEventListener?.('voiceschanged',voiceListener);
   voiceTimer=setTimer(()=>{if(token!==speechToken)return;try{const next=getVoice();if(next.voice)play(next.voice);else fail('voice-missing');}catch(_){fail('tts-failed');}},2000);
   return true;
  } catch(_){fail('tts-failed');return false;}
 }
 return {start,speak,stopListening,stopSpeaking,stop(){stopListening();stopSpeaking();},supported,canSpeak,isListening:()=>recognizer!==null};
}
return {create,chooseVoice,eligibleVoices};
});
