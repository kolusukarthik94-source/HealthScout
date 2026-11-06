/* MediMitra: short, reviewed application guidance. No patient records, model calls or invented availability. */
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.ScoutGuide=api;})(typeof window!=='undefined'?window:this,()=>{
'use strict';
const links={workspace:['Open workspace','వర్క్‌స్పేస్','वर्कस्पेस खोलें','/admin'],home:['Home','హోమ్','होम','/'],search:['Find hospitals','ఆసుపత్రులను వెతకండి','अस्पताल खोजें','/routine'],map:['Open India Map','భారత మ్యాప్','भारत का नक्शा','/map'],emergency:['Emergency search','అత్యవసర శోధన','आपातकालीन खोज','/emergency?locate=1'],bookings:['My bookings','నా బుకింగ్‌లు','मेरी बुकिंग','/my-bookings'],reports:['Open Reports','నివేదికలు','रिपोर्ट देखें','/analytics'],staff:['Staff sign in','సిబ్బంది సైన్ ఇన్','स्टाफ साइन इन','/admin/login'],registration:['Hospital registration','ఆసుపత్రి నమోదు','अस्पताल पंजीकरण','/hospital-registration'],login:['Patient sign in','రోగి సైన్ ఇన్','मरीज़ साइन इन','/login'],updates:['My updates','నా అప్‌డేట్‌లు','मेरे अपडेट','/notifications']};
// English, Telugu and Hindi replies use the same actions and privacy boundaries.
const topics={
 "welcome": {
  "text": [
   "Hi, I’m MediMitra! Ask for hospitals in a city, or tap live location.",
   "నమస్కారం. నేను మెడిమిత్ర. ఆసుపత్రులు లేదా బుకింగ్ గురించి అడగండి.",
   "नमस्ते! मैं MediMitra हूँ। अस्पताल, बुकिंग या इस पेज के बारे में पूछें। कहाँ से शुरू करें?"
  ],
  "actions": []
 },
 "identity": {
  "text": [
   "I’m MediMitra, your friendly HealthScout guide. I help you use the app—not diagnose health problems.",
   "నేను మెడిమిత్ర, మీ హెల్త్ స్కౌట్ గైడ్. యాప్ వాడటంలో సహాయం చేస్తాను; వైద్య నిర్ధారణ చేయను.",
   "मैं MediMitra, आपका HealthScout गाइड हूँ। ऐप इस्तेमाल करने में मदद करता हूँ; बीमारी का निदान नहीं करता।"
  ],
  "actions": []
 },
 "gratitude": {
  "text": [
   "You’re welcome! I’m here when you need a hand.",
   "సంతోషం! సహాయం కావాలంటే అడగండి.",
   "ज़रूर! मदद चाहिए तो पूछें।"
  ],
  "actions": []
 },
 "home": {
  "text": [
   "Home has your main search and shortcuts to maps, emergency care, bookings and reports. What would you like to open?",
   "హోమ్‌లో శోధన, మ్యాప్, అత్యవసర పేజీ, బుకింగ్‌లు, నివేదికలు ఉన్నాయి. ఏది తెరవాలి?",
   "होम में खोज, नक्शा, आपातकालीन पेज, बुकिंग और रिपोर्ट हैं। क्या खोलना चाहेंगे?"
  ],
  "actions": [
   "home"
  ]
 },
 "workspace": {
  "text": [
   "Choose your hospital, then a workspace tab: beds, appointments, doctors or staff. Check the hospital before saving. Your role controls which actions are available.",
   "ఆసుపత్రిని ఎంచుకుని పడకలు, అపాయింట్‌మెంట్లు, వైద్యులు లేదా సిబ్బంది ట్యాబ్ తెరవండి. సేవ్ చేసే ముందు ఆసుపత్రిని చూడండి. మీ పాత్ర ప్రకారం అనుమతులు ఉంటాయి.",
   "अस्पताल चुनें, फिर बेड, अपॉइंटमेंट, डॉक्टर या स्टाफ टैब खोलें। सेव करने से पहले अस्पताल जाँचें। काम आपकी भूमिका के अनुसार उपलब्ध हैं।"
  ],
  "actions": [
   "workspace"
  ]
 },
 "search": {
  "text": [
   "Search for a hospital, doctor or city. Open a hospital for its details. You can also ask: “Find hospitals in Chennai”.",
   "ఆసుపత్రి, వైద్యుడు లేదా నగరాన్ని వెతకండి. వివరాల కోసం ఆసుపత్రి తెరవండి. “Find hospitals in Chennai” అని కూడా అడగవచ్చు.",
   "अस्पताल, डॉक्टर या शहर खोजें। विवरण के लिए अस्पताल चुनें। “Find hospitals in Chennai” भी पूछ सकते हैं।"
  ],
  "actions": [
   "search",
   "map"
  ]
 },
 "map": {
  "text": [
   "Enter a city and choose a radius. Tap a result to see its pin. Map listings show locations, not confirmed beds or bookable appointments.",
   "నగరం, దూర పరిధి ఎంచుకోండి. పిన్ కోసం ఫలితం నొక్కండి. మ్యాప్ ప్రదేశాలను మాత్రమే చూపుతుంది; పడకలు లేదా బుకింగ్ నిర్ధారణ కాదు.",
   "शहर और दूरी चुनें। पिन देखने के लिए परिणाम दबाएँ। नक्शा स्थान दिखाता है; बेड या बुकिंग की पुष्टि नहीं करता।"
  ],
  "actions": [
   "map"
  ]
 },
 "booking": {
  "text": [
   "Sign in, choose a hospital and doctor, then pick an available slot. Review and submit your request. Track confirmation in My bookings.",
   "సైన్ ఇన్ చేసి ఆసుపత్రి, వైద్యుడు, అందుబాటులో ఉన్న స్లాట్ ఎంచుకోండి. వివరాలు చూసి సమర్పించండి. నా బుకింగ్‌లలో నిర్ధారణ చూడండి.",
   "साइन इन करें, अस्पताल और डॉक्टर चुनें, फिर उपलब्ध स्लॉट लें। विवरण जाँचकर अनुरोध भेजें। पुष्टि My bookings में देखें।"
  ],
  "actions": [
   "search",
   "bookings"
  ]
 },
 "beds": {
  "text": [
   "Open one hospital’s bed report. Check its source and time. Sample or expired reports don’t confirm availability. Call the hospital before relying on a count.",
   "ఒక ఆసుపత్రి పడకల నివేదికలో మూలం, సమయం చూడండి. నమూనా లేదా పాత నివేదిక లభ్యతను నిర్ధారించదు. ఆసుపత్రికి కాల్ చేసి నిర్ధారించండి.",
   "एक अस्पताल की बेड रिपोर्ट में स्रोत और समय देखें। नमूना या पुरानी रिपोर्ट उपलब्धता की पुष्टि नहीं करती। अस्पताल को कॉल करके पुष्टि करें।"
  ],
  "actions": [
   "search",
   "reports"
  ]
 },
 "reports": {
  "text": [
   "Select a hospital in Reports. Its charts use available records and refresh automatically. Sample data is labelled; missing or stale reports mean availability is unknown.",
   "నివేదికల్లో ఆసుపత్రి ఎంచుకోండి. దాని రికార్డులతో చార్ట్‌లు నవీకరిస్తాయి. నమూనా డేటా గుర్తించబడుతుంది; పాత నివేదికలో లభ్యత తెలియదు.",
   "Reports में अस्पताल चुनें। चार्ट उसके रिकॉर्ड से अपडेट होते हैं। नमूना डेटा चिन्हित है; पुरानी रिपोर्ट में उपलब्धता अज्ञात है।"
  ],
  "actions": [
   "reports"
  ]
 },
 "emergency": {
  "text": [
   "Emergency search uses your location. Travel times are rough; call to confirm care. In immediate danger, contact local emergency services.",
   "అత్యవసర పేజీలో మీ స్థానం లేదా జిల్లా ఎంచుకోండి. సమయాలు అంచనాలు మాత్రమే. పడకల కోసం కాల్ చేయండి. అత్యవసర ప్రమాదమైతే వెంటనే స్థానిక అత్యవసర సేవలను సంప్రదించండి.",
   "Emergency में अपना स्थान या जिला चुनें। समय अनुमान है, लाइव ट्रैफिक या एम्बुलेंस समय नहीं। बेड की फोन पर पुष्टि करें। गंभीर खतरे में तुरंत स्थानीय आपातकालीन सेवा से संपर्क करें।"
  ],
  "actions": [
   "emergency"
  ]
 },
 "tracking": {
  "text": [
   "Open My bookings to see your request, status and appointment pass. Updates has your notifications. Keep booking passes and patient details private.",
   "నా బుకింగ్‌లలో అభ్యర్థన, స్థితి, పాస్ చూడండి. Updates లో నోటిఫికేషన్లు ఉంటాయి. రోగి వివరాలు, పాస్ గోప్యంగా ఉంచండి.",
   "My bookings में अनुरोध, स्थिति और पास देखें। सूचनाएँ Updates में हैं। पास और मरीज़ के विवरण निजी रखें।"
  ],
  "actions": [
   "bookings",
   "updates"
  ]
 },
 "cancel": {
  "text": [
   "Open My bookings, choose your appointment and use its cancellation option. Review before confirming. I can guide you, but I won’t change or cancel records.",
   "నా బుకింగ్‌లలో అపాయింట్‌మెంట్ రద్దు ఎంపిక వాడండి. నిర్ధారణకు ముందు చూడండి. నేను మార్గదర్శనం మాత్రమే చేస్తాను; రికార్డులు మార్చను.",
   "My bookings में अपॉइंटमेंट का रद्द करने वाला विकल्प चुनें। पुष्टि से पहले जाँचें। मैं समझाता हूँ; रिकॉर्ड बदलता या रद्द नहीं करता।"
  ],
  "actions": [
   "bookings"
  ]
 },
 "registration": {
  "text": [
   "Sign in to your account, then register a hospital or request staff access. A superadmin must approve it. Hospitals don’t need an online database to join.",
   "మీ ఖాతాలో సైన్ ఇన్ చేసి ఆసుపత్రి నమోదు లేదా సిబ్బంది అనుమతి కోరండి. సూపర్ అడ్మిన్ ఆమోదం అవసరం. ఆన్‌లైన్ డేటాబేస్ అవసరం లేదు.",
   "अपने खाते से अस्पताल दर्ज करें या स्टाफ पहुँच माँगें। सुपरएडमिन की स्वीकृति ज़रूरी है। अस्पताल को ऑनलाइन डेटाबेस की आवश्यकता नहीं है।"
  ],
  "actions": [
   "registration"
  ]
 },
 "staff": {
  "text": [
   "Use Admin / Staff with an approved account. Access depends on your role and assigned hospital. Waiting for approval? Check your hospital application.",
   "ఆమోదించిన ఖాతాతో Admin / Staff లో సైన్ ఇన్ చేయండి. మీ పాత్ర, ఆసుపత్రి ఆధారంగా అనుమతులు ఉంటాయి. ఆమోద స్థితిని దరఖాస్తులో చూడండి.",
   "स्वीकृत खाते से Admin / Staff खोलें। पहुँच भूमिका और अस्पताल पर निर्भर है। स्वीकृति का इंतज़ार है? अपना आवेदन देखें।"
  ],
  "actions": [
   "staff",
   "registration"
  ]
 },
 "updates": {
  "text": [
   "Approved staff publish bed reports from their workspace. Pages refresh those reports automatically. Without a hospital report or connected feed, real availability stays unknown.",
   "ఆమోదించిన సిబ్బంది వర్క్‌స్పేస్ నుంచి నివేదిక ఇస్తారు. పేజీలు వాటిని నవీకరిస్తాయి. ఆసుపత్రి నివేదిక లేదా ఫీడ్ లేకుండా నిజ లభ్యత తెలియదు.",
   "स्वीकृत स्टाफ वर्कस्पेस से बेड रिपोर्ट देता है। पेज उन्हें अपडेट करते हैं। अस्पताल रिपोर्ट या जुड़े फीड के बिना वास्तविक उपलब्धता अज्ञात रहती है।"
  ],
  "actions": [
   "workspace"
  ]
 },
 "source": {
  "text": [
   "India Map uses the public OpenStreetMap/Healthsites catalogue. Bed reports are separate. Sample records are labelled; check each source and date. I don’t invent hospital data.",
   "మ్యాప్ ఓపెన్ స్ట్రీట్ మ్యాప్, హెల్త్ సైట్స్ డేటా వాడుతుంది. పడకల నివేదికలు వేరు. నమూనా డేటా గుర్తించబడుతుంది; మూలం, తేదీ చూడండి. నేను డేటాను కల్పించను.",
   "नक्शा OpenStreetMap/Healthsites सूची इस्तेमाल करता है। बेड रिपोर्ट अलग हैं। नमूना रिकॉर्ड चिन्हित हैं; स्रोत और तारीख देखें। मैं डेटा नहीं बनाता।"
  ],
  "actions": [
   "map",
   "reports"
  ]
 },
 "privacy": {
  "text": [
   "Keep personal and medical details out of chat. I don’t read records or save chats. Voice may use your browser’s provider; only reviewed app guidance is spoken.",
   "వ్యక్తిగత, వైద్య, లాగిన్ వివరాలు చాట్‌లో ఇవ్వవద్దు. నేను రోగి రికార్డులు చదవను. హెల్త్ స్కౌట్ చాట్ సేవ్ చేయదు; బ్రౌజర్ వాయిస్ సేవ ఆడియోను ప్రాసెస్ చేయవచ్చు.",
   "निजी, मेडिकल या लॉगिन विवरण चैट में न दें। मैं मरीज़ रिकॉर्ड नहीं पढ़ता। HealthScout चैट सेव नहीं करता; ब्राउज़र की वॉयस सेवा ऑडियो प्रोसेस कर सकती है।"
  ],
  "actions": []
 },
 "voice": {
  "text": [
   "Tap Talk, review the voice notice, then speak. Check the words before Send. Replies keep the same soft female voice.",
   "మాట్లాడండి బటన్ నొక్కండి. అనుమతి ఇచ్చి మాట్లాడండి. వినిపించిన పదాలు సరిచూసి పంపండి.",
   "बोलें दबाकर छोटा प्रश्न पूछें। सुनने के लिए Speak replies चालू करें। माइक अनुमति और ब्राउज़र वॉयस समर्थन चाहिए।"
  ],
  "actions": []
 },
 "login": {
  "text": [
   "Patient / Visitor is for your visits. Admin / Staff is for approved hospital teams. Sign in with your own account; never share your password here.",
   "మీ సందర్శనలకు Patient / Visitor; ఆమోదించిన సిబ్బందికి Admin / Staff. మీ ఖాతాతో సైన్ ఇన్ చేయండి; పాస్‌వర్డ్ ఇక్కడ ఇవ్వవద్దు.",
   "अपनी विज़िट के लिए Patient / Visitor, स्वीकृत टीम के लिए Admin / Staff चुनें। अपने खाते से साइन इन करें; पासवर्ड यहाँ न दें।"
  ],
  "actions": [
   "login",
   "staff"
  ]
 },
 "medical": {
  "text": [
   "I help with HealthScout, not diagnosis or medicines. Please speak to a qualified clinician. If it’s urgent, contact local emergency services or open Emergency for contact options.",
   "నేను యాప్ సహాయం చేస్తాను; వైద్య నిర్ధారణ లేదా మందులు సూచించను. వైద్యుడిని సంప్రదించండి. అత్యవసరమైతే స్థానిక అత్యవసర సేవలను సంప్రదించండి.",
   "मैं ऐप में मदद करता हूँ, निदान या दवा नहीं देता। योग्य चिकित्सक से बात करें। गंभीर स्थिति में स्थानीय आपातकालीन सेवा से संपर्क करें।"
  ],
  "actions": [
   "search",
   "emergency"
  ]
 },
 "fallback": {
  "text": [
   "I don’t have verified information for that. Try “book a visit”, “check beds” or “find hospitals in Chennai”.",
   "దీనికి నమ్మదగిన సమాచారం నా వద్ద లేదు. ఆసుపత్రులు లేదా బుకింగ్ గురించి అడగండి.",
   "मैं HealthScout में मदद कर सकता हूँ। बुकिंग, बेड या इस पेज के बारे में पूछें।"
  ],
  "actions": [
   "search"
  ]
 }
};
function languageIndex(lang){return lang==='te'?1:lang==='hi'?2:0;}
function topic(key,lang='en'){const data=topics[key]||topics.fallback,i=languageIndex(lang);return{topic:key,text:data.text[i],actions:data.actions.map(k=>({label:links[k][i],href:links[k][3]}))};}
function context(path){
 path=String(path).split('?')[0];
 if(path==='/hospital-registration')return 'registration';
 if(path==='/admin/login')return 'staff';
 if(path.startsWith('/admin')||path==='/settings')return 'workspace';
 if(path==='/login'||path==='/register')return 'login';
 if(path==='/map')return 'map';if(path==='/emergency')return 'emergency';
 if(path==='/analytics')return 'reports';if(path==='/my-bookings'||path.startsWith('/appointments/'))return 'tracking';
 if(path==='/notifications')return 'tracking';if(path.startsWith('/hospitals/'))return 'booking';return 'search';
}
function isSensitive(value){
 const q=String(value||'').normalize('NFKC').toLowerCase();
 return (q.match(/\p{N}/gu)||[]).length>=5 || /(?:@|password|passcode|secret|otp|api.?key|access.?token|my name|my phone|my email|my address|my account|aadhaar|aadhar|medical record|patient record|diagnos|prescription|privacy|personal data|private|పాస్‌వర్డ్|గోప్యత|पासवर्ड|गोपनीय)/u.test(q);
}
function reply(question,{lang='en',path='/',previousTopic=null}={}){
 let q=String(question||'').normalize('NFKC').trim().slice(0,240).toLowerCase();
 const addressed=/^(?:(?:hey|hi|hello)\s+)?(?:medi\s*(?:mitra|mithra)|మెడిమిత్ర|मेडिमित्र)(?=$|[\s,!.:])/u.test(q);
 q=q.replace(/^(?:(?:hey|hi|hello)\s+)?(?:medi\s*(?:mitra|mithra)|మెడిమిత్ర|मेडिमित्र)(?=$|[\s,!.:])[\s,!.:]*/u,'');
 if(addressed&&!q)return topic('identity',lang);
 if(!q)return topic('welcome',lang);
 if(isSensitive(question))return topic('privacy',lang);
 const destinations={'home':'/','home page':'/','reports':'/analytics','hospital reports':'/analytics','my bookings':'/my-bookings','bookings':'/my-bookings','india map':'/map','map':'/map','emergency':'/emergency?locate=1','staff login':'/admin/login','admin portal':'/admin/login','hospital registration':'/hospital-registration','notifications':'/notifications'};
 const nav=q.match(/^(?:open|go to|take me to|show)(?: the)?\s+(.+?)[.!?]*$/u);
 if(nav&&destinations[nav[1]]){const result=topic(destinations[nav[1]]==='/'?'home':context(destinations[nav[1]]),lang);result.request={kind:'navigate',href:destinations[nav[1]]};return result;}
 if(/(?:suicid|kill myself|hurt myself|self.harm|chest pain|can't breathe|cannot breathe|bleeding|unconscious|heart attack|అత్యవసర|ఊపిరి|गंभीर|सांस नहीं|emergency|ambulance)/u.test(q))return topic('emergency',lang);
 if(/(?:symptom|diagnos|medicine|medication|dose|treatment|fever|pain|disease|లక్షణ|మందు|జ్వరం|दवा|बुखार|दर्द|इलाज)/u.test(q))return topic('medical',lang);
 if(/^(?:who are you|what(?:'s| is) your name|your name|are you a bot|are you ai|నువ్వెవరు|మీ పేరు|आप कौन|तुम कौन)/u.test(q))return topic('identity',lang);
 if(/^(?:thank(?:s| you)|cheers|ధన్యవాదాలు|धन्यवाद)[!. ]*$/u.test(q))return topic('gratitude',lang);

 if(/^(?:show|load|give me)(?: some)? more(?: hospitals?| results)?[.!?]*$/u.test(q)){const result=topic('map',lang);result.request={kind:'more'};return result;}
 if(previousTopic==='booking'&&/^(?:where (?:do i|can i) (?:see|check|track) (?:it|that)|what next|after that)[?.!]*$/u.test(q))return topic('tracking',lang);
 if(previousTopic&&topics[previousTopic]&&/^(?:how|show me|tell me more|next step|ఎలా|कैसे)[?.!]*$/u.test(q))return topic(previousTopic,lang);
 if(/(?:this page|guide me|show me around|what can i do here|ఈ పేజీ|यह पेज|इस पेज)/u.test(q))return topic(context(path),lang);
 if(/(?:data.*(?:from|real|fake)|where.*data|source|sample|demo|నమూనా|డేటా|डेटा|नमूना)/u.test(q))return topic('source',lang);
 if(/(?:register.*hospital|hospital.*regist|licen[cs]e|join.*hospital|apply|application|approval|నమోదు|పंजीकरण|पंजीकरण|आवेदन)/u.test(q))return topic('registration',lang);
 if(/(?:update.*bed|report.*bed|bed.*update|publish.*report|నవీకర|अपडेट)/u.test(q))return topic('updates',lang);
 if(/(?:staff|admin|permission|role|సిబ్బంది|అడ్మిన్|स्टाफ|एडमिन)/u.test(q))return topic('staff',lang);
 if(/(?:cancel|reschedule|change.*(?:booking|appointment)|రద్దు|रद्द)/u.test(q))return topic('cancel',lang);
 if(/(?:my booking|my appointment|booking status|appointment status|pass|token|notification|updates|నా బుకింగ్|స్థితి|मेरी बुकिंग|स्थिति)/u.test(q))return topic('tracking',lang);
 if(/(?:book|appointment|slot|consultation|బుకింగ్|అపాయింట్|స్లాట్|बुकिंग|अपॉइंटमेंट|स्लॉट)/u.test(q))return topic('booking',lang);
 if(/(?:report|chart|analytics|graph|నివేదిక|రిపోర్ట్|रिपोर्ट|चार्ट)/u.test(q))return topic('reports',lang);
 if(/(?:bed|icu|oxygen|ventilator|availability|available|పడక|ఆక్సిజన్|బెడ్|बेड|ऑक्सीजन|उपलब्ध)/u.test(q))return topic('beds',lang);
 if(/(?:use my (?:live )?location|gps|hospitals?.*(?:near(?:by)? me|near me)|(?:nearest|nearby) hospitals?)/u.test(q)){const result=topic('map',lang);result.request={kind:'location'};return result;}
 if(/(?:gps|nearest|near(?:by)? me|location|distance|travel time|దగ్గర|దూరం|स्थान|नज़दीक|नजदीक|दूरी)/u.test(q))return topic('emergency',lang);
 if(/(?:voice|speech|microphone|mic\b|tts|stt|speak|listen|మాట్లాడ|వాయిస్|మైక్|आवाज़|आवाज|माइक)/u.test(q))return topic('voice',lang);
 if(/(?:sign.?in|log.?in|account|సైన్|ఖాతా|लॉगिन|खाता)/u.test(q))return topic('login',lang);
 // Only an explicit, short place search creates a public catalogue query.
 const city=q.replace(/\s+please[?.!]*$/u,'').match(/^(?:(?:please|can you|could you)\s+)?(?:(?:find|search(?: for)?|show)(?: me)?\s+)?(?:(?:a|some)\s+)?hospitals?\s+(?:in|nearby(?:\s+in)?|near|around|at)\s+([\p{L}\p{M} .'-]{2,80})[?.!]?$/u);
 if(city){
  const place=city[1].replace(/[?.!]+$/,'').trim();
  if(place&&place.split(/\s+/).length<=6){
   const i=languageIndex(lang),answer=topic('map',lang);
   const display=place.replace(/(^|[\s-])(\p{L})/gu,(_,space,letter)=>space+letter.toUpperCase());
   answer.text=[`Open the map for hospital locations around ${display}. Map listings do not confirm bed availability.`,`${display} చుట్టూ ఆసుపత్రుల స్థానాల కోసం మ్యాప్ తెరవండి. మ్యాప్‌లో పడకల లభ్యత నిర్ధారించబడదు.`,`${display} के आसपास अस्पतालों की जगह देखने के लिए मैप खोलें। मैप लिस्टिंग बेड की उपलब्धता की पुष्टि नहीं करती।`][i];
   answer.request={kind:'city',city:place};
   answer.actions=[{label:links.map[i],href:'/map?'+new URLSearchParams({city:place}).toString()}];return answer;
  }
 }
 if(/^(?:(?:go|open|show)(?: me)?(?: to)? )?home(?: page)?[.!]?$/u.test(q))return topic('home',lang);
 if(/(?:map|india|మ్యాప్|నకశ|नक्शा|मानचित्र)/u.test(q))return topic('map',lang);
 if(/(?:hospital|doctor|specialty|search|find|ఆసుపత్రి|వైద్య|వెత|अस्पताल|डॉक्टर|खोज)/u.test(q))return topic('search',lang);
 if(/^(hi|hello|hey|thanks|thank you|నమస్కారం|నమస్తే|नमस्ते)[!. ]*$/u.test(q))return topic('welcome',lang);
 return topic('fallback',lang);
}
function safeHref(href){
 try{
  const u=new URL(href,'https://healthscout.invalid');
  if(u.origin!=='https://healthscout.invalid'||u.hash||!Object.values(links).some(v=>v[3].split('?')[0]===u.pathname))return null;
  const keys=[...u.searchParams.keys()];
  if(!keys.length)return u.pathname;
  if(u.pathname==='/emergency'&&keys.length===1&&keys[0]==='locate'&&u.searchParams.get('locate')==='1')return '/emergency?locate=1';
  const city=u.searchParams.get('city');
  if(u.pathname==='/map'&&keys.length===1&&keys[0]==='city'&&city&&city.length<=80&&!isSensitive(city)&&/^[\p{L}\p{M} .'-]+$/u.test(city))return '/map?'+new URLSearchParams({city});
  return null;
 }catch(_){return null;}
}
const speechNotices={
 results:['I found public hospital listings. Beds are unverified.','ఆసుపత్రుల జాబితా దొరికింది. పడకలు నిర్ధారించబడలేదు.','अस्पतालों की सूची मिली। बेड की उपलब्धता सत्यापित नहीं है।'],
 empty:['No listings found. Try another city.','జాబితా దొరకలేదు. మరో నగరం ప్రయత్నించండి.','अस्पताल नहीं मिले। दूसरा शहर खोजें।'],
 more:['Here are more hospitals.','మరిన్ని ఆసుపత్రులు ఇవిగో.','ये रहे और अस्पताल।'],
 noMore:['No more results. Search another city.','మరిన్ని ఫలితాలు లేవు. మరో నగరం వెతకండి.','और परिणाम नहीं हैं। दूसरा शहर खोजें।'],
 error:['Search could not finish. Please try again.','శోధన పూర్తి కాలేదు. మళ్లీ ప్రయత్నించండి.','खोज पूरी नहीं हुई। फिर कोशिश करें।']
};
function speechNotice(key,lang='en'){return (speechNotices[key]||speechNotices.error)[languageIndex(lang)];}
function safeSpeech(text,lang='en'){
 // Never send typed text, transcripts, city names, records or server errors to TTS.
 const index=languageIndex(lang);
 const allowed=[...Object.values(topics).map(t=>t.text[index]),...Object.values(speechNotices).map(t=>t[index])];
 return allowed.includes(text)?text:speechNotice('error',lang);
}
return {reply,topic,context,safeHref,isSensitive,safeSpeech,speechNotice};
});
