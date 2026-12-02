/* Private UI never stores patient details or responses in browser storage. */
(() => {
  const text = (key, fallback) => {
    const lang = document.documentElement.lang || 'en';
    return typeof TRANSLATIONS !== 'undefined' ? (TRANSLATIONS[lang]?.[key] || fallback) : fallback;
  };
  const feedback = (form, message) => {
    let area=form.querySelector('.ops-feedback');
    if (!area) { area=document.createElement('p');area.className='ops-feedback error';area.setAttribute('role','alert');form.append(area); }
    area.textContent=message;area.scrollIntoView({block:'nearest',behavior:window.matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'});
  };
  document.addEventListener('submit',async event => {
      const form=event.target.closest('form[data-enhanced]');
      if(!form)return;
      event.preventDefault();
      if(form.dataset.busy) return;
      const data=new FormData(form, event.submitter);
      const buttons=[...form.querySelectorAll('button[type=submit],button:not([type])')];
      const disabled=buttons.map(b=>b.disabled);
      form.dataset.busy='1';form.setAttribute('aria-busy','true');buttons.forEach(b=>b.disabled=true);
      try {
        const response=await fetch(form.getAttribute('action'),{method:'POST',body:data,credentials:'same-origin',cache:'no-store'});
        if(response.ok && response.redirected){window.location.assign(response.url);return;}
        const type=response.headers.get('content-type')||'';
        let message;
        if(type.includes('application/json')) {const body=await response.json();message=typeof body.detail==='string'?body.detail:text('checkFields','Please check all required fields.');}
        else {const doc=new DOMParser().parseFromString(await response.text(),'text/html');message=doc.querySelector('.ops-feedback.error')?.textContent;}
        feedback(form,message||text('saveFailed','Changes were not saved. Please try again.'));
      } catch {feedback(form,text('networkFailed','Connection failed. Check your connection before trying again.'));}
      finally{delete form.dataset.busy;form.removeAttribute('aria-busy');buttons.forEach((b,i)=>b.disabled=disabled[i]);}
  });
  const search=document.getElementById('appointmentSearch'),status=document.getElementById('appointmentStatus');
  if (search && status) {
    const dateFilter=document.getElementById('appointmentDate');
    function filter(){
      const cards=[...document.querySelectorAll('[data-booking-status]')];
      const corpus=cards.map(card=>card.textContent.toLocaleLowerCase());
      let visible=0;
      const query=search.value.trim().toLocaleLowerCase();
      cards.forEach((card,index)=>{
        const match=corpus[index].includes(query) && (status.value==='all'||status.value===card.dataset.bookingStatus) && (!dateFilter.value||dateFilter.value===card.dataset.bookingDate);
        card.hidden=!match;visible+=Number(match);
      });
      document.getElementById('appointmentNoMatches').hidden=visible>0||cards.length===0;
      document.getElementById('appointmentResultCount').textContent=`${visible} / ${cards.length} ${text('resultsShown','results shown')}`;
    }
    document.getElementById('appointmentFilterTools').hidden=false;
    document.querySelector('[data-local-booking-search]')?.addEventListener('submit',event=>{event.preventDefault();filter();document.getElementById('appointmentResultCount').scrollIntoView({block:'center',behavior:window.matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'});});
    search.addEventListener('input',filter);status.addEventListener('change',filter);dateFilter.addEventListener('change',filter);
    document.getElementById('appointmentClearFilters').addEventListener('click',()=>{search.value='';status.value='all';dateFilter.value='';filter();search.focus();});
    document.addEventListener('healthscout:language',filter);document.addEventListener('healthscout:live',filter);filter();
  }
  function dates(){const lang=document.documentElement.lang==='te'?'te-IN':document.documentElement.lang==='hi'?'hi-IN':'en-IN';document.querySelectorAll('[data-epoch]').forEach(el=>{el.textContent=new Date(Number(el.dataset.epoch)*1000).toLocaleString(lang,{timeZone:'Asia/Kolkata',dateStyle:'medium',timeStyle:'short'})+' IST';});}
  dates();document.addEventListener('healthscout:language',dates);
  document.addEventListener('healthscout:live',()=>{if(typeof applyLanguage==='function')applyLanguage(document.documentElement.lang);dates();refreshNotifications();});
  async function refreshNotifications(){
    if(document.body.dataset.authenticated!=='true'||document.hidden) return;
    try {const response=await fetch('/api/v1/notifications',{credentials:'same-origin',cache:'no-store'});if(!response.ok)return;const data=await response.json();document.querySelectorAll('[data-notification-count]').forEach(el=>{el.textContent=data.unread;el.hidden=!data.unread;});}catch{/* Retry at next visible refresh. */}
  }
  refreshNotifications();setInterval(refreshNotifications,30000);
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)refreshNotifications();});

  const modal=document.getElementById('appointmentModal');
  if(!modal)return;
  const form=modal.querySelector('form'),date=document.getElementById('modalDate'),grid=document.getElementById('slotOptions'),state=document.getElementById('slotState'),submit=form.querySelector('[type=submit]');
  let requestId=0,lastFocus,slotController;
  let background=[],wasOpen=false,previousOverflow;
  let slotBusy=false;
  window.loadAppointmentSlots=async function({background=false}={}){
    if(background && (slotBusy || form.dataset.busy || document.hidden || !modal.classList.contains('active')))return;
    let chosen=background?form.querySelector('input[name=time_slot]:checked')?.value:null;
    const request=++requestId;slotController?.abort();slotController=new AbortController();slotBusy=true;
    const controller=slotController,timeout=setTimeout(()=>controller.abort(),15000);
    const doctor=document.getElementById('modalDoctorId').value,day=date.value;
    if(!background){grid.replaceChildren();submit.disabled=true;state.textContent=text('loadingSlots','Loading available times…');}
    state.removeAttribute('data-i18n');grid.setAttribute('aria-busy','true');
    try {
      const response=await fetch(`/api/v1/doctors/${encodeURIComponent(doctor)}/slots?date=${encodeURIComponent(day)}`,{cache:'no-store',credentials:'omit',signal:controller.signal});
      const data=await response.json();if(request!==requestId)return;
      if(!response.ok)throw new Error(typeof data.detail==='string'?data.detail:text('slotsFailed','Could not load available times.'));
      if(String(data.doctor_id)!==doctor || data.date!==day || !Array.isArray(data.slots) || data.slots.some(slot=>typeof slot!=='string'))throw new Error('Could not verify available times.');
      if(background)chosen=form.querySelector('input[name=time_slot]:checked')?.value;
      const old=[...grid.querySelectorAll('input')].map(input=>input.value);
      const kept=chosen && data.slots.includes(chosen);
      if(JSON.stringify(old)!==JSON.stringify(data.slots)){
        const focused=document.activeElement?.name==='time_slot'?document.activeElement.value:null;
        grid.replaceChildren();
        data.slots.forEach(slot=>{const label=document.createElement('label'),input=document.createElement('input'),caption=document.createElement('span');input.type='radio';input.name='time_slot';input.value=slot;input.required=true;input.checked=Boolean(kept&&slot===chosen);caption.textContent=slot;input.addEventListener('change',()=>submit.disabled=false);label.append(input,caption);grid.append(label);if(slot===focused)input.focus({preventScroll:true});});
        if(focused&&!data.slots.includes(focused))date.focus({preventScroll:true});
      }
      grid.querySelectorAll('input').forEach(input=>input.checked=Boolean(kept&&input.value===chosen));
      submit.disabled=!form.querySelector('input[name=time_slot]:checked');
      state.textContent=chosen&&!kept ? 'That time is no longer available. Please choose another slot.' :
        data.slots.length ? text('chooseSlot','Choose an available time. All times are India Standard Time.')+' Checks every 15 seconds.' : text('noSlots','No slots are available on this date. Choose another date.');
    }catch(error){if(request===requestId){grid.replaceChildren();submit.disabled=true;state.textContent=error.name==='AbortError'?text('slotsFailed','Could not load available times.'):error.message||text('slotsFailed','Could not load available times.');}}
    finally{clearTimeout(timeout);if(request===requestId){slotBusy=false;grid.removeAttribute('aria-busy');}}
  };
  setInterval(()=>window.loadAppointmentSlots({background:true}),15000);
  document.addEventListener('visibilitychange',()=>{
    if(document.hidden){requestId++;slotController?.abort();slotBusy=false;}
    else window.loadAppointmentSlots({background:true});
  });
  document.addEventListener('healthscout:connection',event=>{
    if(event.detail?.available)window.loadAppointmentSlots({background:true});
  });
  window.addEventListener('online',()=>window.loadAppointmentSlots({background:true}));
  window.addEventListener('offline',()=>{requestId++;slotController?.abort();slotBusy=false;grid.replaceChildren();submit.disabled=true;state.textContent='Offline. Reconnect to check available times.';});
  date.addEventListener('change',window.loadAppointmentSlots);
  form.addEventListener('submit',async event=>{
    event.preventDefault();if(form.dataset.busy)return;requestId++;slotController?.abort();slotBusy=false;form.dataset.busy='1';form.setAttribute('aria-busy','true');submit.disabled=true;
    const cancel=form.querySelector('[type=button]');cancel.disabled=true;
    const data=Object.fromEntries(new FormData(form));data.hospital_id=Number(data.hospital_id);data.doctor_id=Number(data.doctor_id);
    try{const response=await fetch('/api/v1/appointments',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});const body=await response.json();if(!response.ok){feedback(form,typeof body.detail==='string'?body.detail:text('checkFields','Please check all required fields.'));if(response.status===401)feedback(form,text('signInAgain','Your session ended. Sign in again to book.'));await window.loadAppointmentSlots();return;}window.location.assign(`/hospitals/${body.hospital_id}?booked=1&app_id=${body.id}`);
    }catch{feedback(form,text('bookingNetworkFailed','Connection interrupted. Check My Bookings before submitting again.'));}
    finally{delete form.dataset.busy;form.removeAttribute('aria-busy');cancel.disabled=false;submit.disabled=!form.querySelector('input[name=time_slot]:checked');}
  });
  // Inert siblings along the ancestor chain: the dialog is inside <main>.
  // Do not inert an ancestor that also contains the dialog itself.
  new MutationObserver(()=>{
    const open=modal.classList.contains('active');
    if(open===wasOpen)return;
    wasOpen=open;
    if(open){
      lastFocus=document.activeElement;
      background=[];
      for(let node=modal;node.parentElement;node=node.parentElement){
        for(const sibling of node.parentElement.children){
          if(sibling!==node && sibling instanceof HTMLElement){background.push([sibling,sibling.inert]);sibling.inert=true;}
        }
        if(node.parentElement===document.body)break;
      }
      previousOverflow=document.body.style.overflow;document.body.style.overflow='hidden';
      date.focus();
    }else{
      requestId++;slotController?.abort();slotBusy=false;
      background.forEach(([node,inert])=>node.inert=inert);background=[];
      document.body.style.overflow=previousOverflow;
      if(lastFocus?.isConnected)lastFocus.focus();
    }
  }).observe(modal,{attributes:true,attributeFilter:['class']});
  modal.addEventListener('click',event=>{if(event.target===modal)closeAppointmentModal();});
  modal.addEventListener('keydown',event=>{if(event.key==='Escape'){event.preventDefault();closeAppointmentModal();return;}if(event.key!=='Tab')return;const items=[...modal.querySelectorAll('button:not(:disabled),input:not([type=hidden]),select,textarea,a[href]')].filter(el=>el.getClientRects().length);const first=items[0],last=items.at(-1);if(event.shiftKey&&document.activeElement===first){event.preventDefault();last?.focus();}else if(!event.shiftKey&&document.activeElement===last){event.preventDefault();first?.focus();}});
})();
