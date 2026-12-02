/* Public aggregate data only. No image charts or generated forecast points. */
(() => {
    'use strict';
    const shell = document.getElementById('liveReports');
    if (!shell) return;
    const byId = id => document.getElementById(id);
    const fields = {district:byId('reportDistrict'), hospital:byId('reportHospital'), ward:byId('reportWard')};
    const panels = ['reportDistribution','reportHospitalBars','reportHistory','reportFees'];
    let controller, serial=0, revision='', expiresAt=null, unavailable=false;
    const number = n => n === null || n === undefined ? '—' : Number(n).toLocaleString('en-IN');
    const date = epoch => new Date(epoch*1000).toLocaleString([], {month:'short',day:'numeric',hour:'2-digit',minute:'2-digit',second:'2-digit'});
    function node(tag, text, className) { const e=document.createElement(tag); if(text!==undefined)e.textContent=text; if(className)e.className=className;return e; }
    function empty(id,text) { byId(id).replaceChildren(node('p',text,'report-empty')); }
    function query() {
        const p=new URLSearchParams({district:fields.district.value,ward:fields.ward.value});
        if(fields.hospital.value)p.set('hospital_id',fields.hospital.value);
        if(byId('reportDemo')?.checked)p.set('include_demo','true');
        return p;
    }
    function options(field, items, placeholder, selected) {
        const signature=JSON.stringify(items);
        if(field.dataset.options!==signature) {
            field.replaceChildren(new Option(placeholder,field===fields.district?'all':''));
            items.forEach(([value,label])=>field.add(new Option(label,String(value))));
            field.dataset.options=signature;
        }
        field.value=selected??'';
    }
    function barChart(id, rows, format=number) {
        const container=byId(id);container.replaceChildren();
        if(!rows.length){empty(id,'No current data for this selection.');return;}
        const max=Math.max(...rows.map(r=>r.value),1);
        rows.forEach(r=>{
            const row=node('div',undefined,'report-bar-row');
            const header=node('div',undefined,'report-bar-label');header.append(node('span',r.label),node('strong',format(r.value)));
            const track=node('div',undefined,'report-bar-track');track.tabIndex=0;
            track.setAttribute('role','img');track.setAttribute('aria-label',`${r.label}: ${format(r.value)}`);
            track.title=`${r.label}: ${format(r.value)}`;
            const fill=node('span',undefined,'report-bar-fill');fill.style.setProperty('--bar-size',`${r.value/max*100}%`);track.append(fill);
            row.append(header,track);container.append(row);
        });
    }
    function distribution(data) {
        const t=data.totals;
        if(!t.current){empty('reportDistribution','No recent bed reports. Hospital staff need to publish a fresh census before this chart can appear.');return;}
        if(!t.total){empty('reportDistribution','Current reports record zero capacity for this ward.');return;}
        const groups=[['Ready',t.available,'#287d67'],['Occupied',t.occupied,'#b91c38'],['Cleaning',t.cleaning,'#aa741c'],['Maintenance',t.maintenance,'#737d91']];
        const wrap=node('div',undefined,'report-donut-layout'),donut=node('div',undefined,'report-donut');
        let angle=0;const segments=groups.map(([,value,color])=>{const from=angle;angle+=value/t.total*100;return `${color} ${from}% ${angle}%`;});
        donut.style.background=`conic-gradient(${segments.join(',')})`;donut.setAttribute('role','img');donut.tabIndex=0;
        donut.setAttribute('aria-label',groups.map(([name,value])=>`${name}: ${value}`).join(', '));
        const centre=node('div',undefined,'report-donut-centre');centre.append(node('strong',number(t.total)),node('span','reported beds'));donut.append(centre);
        const legend=node('div',undefined,'report-legend');groups.forEach(([label,value,color])=>{const row=node('div');const dot=node('i');dot.style.background=color;row.append(dot,node('span',label),node('strong',number(value)));legend.append(row);});
        wrap.append(donut,legend);byId('reportDistribution').replaceChildren(wrap);
    }
    function history(data) {
        if(!data.filters.hospital_id){empty('reportHistory','Choose one hospital above to see its recorded bed updates.');return;}
        if(data.provenance.sample_hidden){empty('reportHistory','Sample history is hidden. No hospital-supplied update history is available.');return;}
        if(data.history.length<2){empty('reportHistory',`Only ${data.history.length} recorded update${data.history.length===1?'':'s'} in the last seven days. The graph appears after at least two updates; no points are invented.`);return;}
        const values=data.history, max=Math.max(...values.map(r=>r.available),1),first=values[0].at,last=values.at(-1).at;
        const ns='http://www.w3.org/2000/svg';
        const svg=document.createElementNS(ns,'svg');svg.setAttribute('viewBox','0 0 520 220');svg.setAttribute('role','img');svg.setAttribute('aria-label','Recorded ready beds over time');svg.classList.add('report-line-chart');
        const points=values.map((r,i)=>({x:35+(last>first?(r.at-first)/(last-first):i/(values.length-1))*460,y:175-r.available/max*145,row:r}));
        const axis=document.createElementNS(ns,'path');axis.setAttribute('d','M35 20 V175 H495');axis.setAttribute('class','report-chart-axis');svg.append(axis);
        const line=document.createElementNS(ns,'polyline');line.setAttribute('points',points.map(p=>`${p.x},${p.y}`).join(' '));line.setAttribute('class','report-chart-line');svg.append(line);
        const detail=node('p','Hover or focus a point to inspect its recorded count.','report-history-detail');detail.setAttribute('role','status');
        points.forEach(p=>{const circle=document.createElementNS(ns,'circle');circle.setAttribute('cx',p.x);circle.setAttribute('cy',p.y);circle.setAttribute('r',5);circle.setAttribute('tabindex','0');circle.setAttribute('class','report-chart-point');const label=`${date(p.row.at)}: ${p.row.available} ready / ${p.row.total} total`;circle.setAttribute('aria-label',label);const title=document.createElementNS(ns,'title');title.textContent=label;circle.append(title);for(const event of ['mouseenter','focus'])circle.addEventListener(event,()=>detail.textContent=label);svg.append(circle);});
        [[35,202,date(first)],[290,202,date(last)],[4,30,String(max)],[12,175,'0']].forEach(([x,y,label])=>{const text=document.createElementNS(ns,'text');text.setAttribute('x',x);text.setAttribute('y',y);text.textContent=label;svg.append(text);});
        const details=node('details',undefined,'report-history-table'),summary=node('summary','View recorded values');details.append(summary);
        const list=node('ul');[...values].reverse().forEach(r=>list.append(node('li',`${date(r.at)} — ${r.available} ready / ${r.total} total`)));details.append(list);
        byId('reportHistory').replaceChildren(svg,detail,details);
    }
    function render(data) {
        expiresAt=data.valid_until;unavailable=false;
        options(fields.district,data.choices.districts.map(x=>[x,x]),'All districts',data.filters.district);
        options(fields.hospital,data.choices.hospitals.map(h=>[h.id,h.name]),'Select a hospital…',data.filters.hospital_id);
        byId('reportContent').hidden=data.selection_required;
        byId('reportSelectionPrompt').hidden=!data.selection_required;
        byId('reportWard').disabled=data.selection_required;
        byId('reportKpis').replaceChildren();
        if(data.selection_required){
            panels.forEach(id=>empty(id,'Select a hospital to view its data.'));
            byId('reportDistrictRows').replaceChildren();
            byId('bedChartDownload').hidden=true;byId('feeChartDownload').hidden=true;return;
        }
        const source=data.provenance.bed_source;
        byId('reportProvenance').textContent=source==='demo' ? (data.provenance.sample_hidden ? 'Availability unknown. This hospital has sample records only. They were created for the project, not received from the hospital. Sample counts and fees are hidden.' : 'SAMPLE DATA — for demonstration only. These counts, fees and recorded changes are not supplied or confirmed by this hospital.') : (source==='staff' ? 'Source: a saved staff report. This is not a direct hospital-server feed; confirm availability with the hospital.' : source==='scrape' ? 'Source: an imported portal report. Confirm current availability with the hospital.' : 'Availability unknown. No eligible hospital report is recorded.');
        if(data.provenance.reported_at)byId('reportProvenance').textContent+=' Saved report: '+date(data.provenance.reported_at)+'.';
        [['Hospitals reporting',`${data.totals.current} / ${data.totals.hospitals}`],['Ready beds',number(data.totals.available)],['Occupied beds',number(data.totals.occupied)],['Reports unconfirmed',number(data.totals.unconfirmed)]].forEach(([label,value])=>{const card=node('div',undefined,'report-kpi');card.append(node('span',label),node('strong',value));byId('reportKpis').append(card);});
        distribution(data);
        const current=data.hospitals.filter(h=>h.current).sort((a,b)=>b.available-a.available);
        byId('reportCoverage').textContent=`${current.length} current / ${data.hospitals.length} listed`;
        barChart('reportHospitalBars',current.slice(0,12).map(h=>({label:h.name,value:h.available})));
        if(current.length>12)byId('reportHospitalBars').append(node('p','Showing the 12 highest ready-bed counts. Filter to inspect one hospital.','field-hint'));
        barChart('reportFees',data.fees.map(f=>({label:`${f.specialty} · ${f.doctors} doctor${f.doctors===1?'':'s'}`,value:f.average})),value=>'₹'+number(value));
        history(data);
        const body=byId('reportDistrictRows');body.replaceChildren();data.districts.forEach(r=>{const tr=node('tr');[r.district,`${r.current} / ${r.hospitals}`,number(r.available),number(r.occupied),number(r.total)].forEach(v=>tr.append(node('td',v)));body.append(tr);});
        if(!data.districts.length){const tr=node('tr'),cell=node('td','No hospitals are listed for this selection.');cell.colSpan=5;tr.append(cell);body.append(tr);}
        for(const [id,kind,show] of [['bedChartDownload','beds',current.length],['feeChartDownload','fees',data.fees.length]]){const link=byId(id);link.hidden=!show;if(show){link.href='/api/v1/reports/chart.png?'+query()+'&kind='+kind;link.setAttribute('download',`healthscout-${kind}.png`);}}
    }
    function clear(message) {
        byId('reportContent').hidden=true;byId('reportSelectionPrompt').hidden=!!fields.hospital.value;
        expiresAt=null;revision='';unavailable=true;
        panels.forEach(id=>empty(id,message));byId('reportKpis').replaceChildren();byId('reportDistrictRows').replaceChildren();
        byId('bedChartDownload').hidden=true;byId('feeChartDownload').hidden=true;byId('reportCoverage').textContent='Current data unavailable';
        byId('reportConnection').textContent='Awaiting current data';byId('reportUpdated').textContent='Previous values cleared';shell.dataset.connection='offline';
    }
    async function refresh(changed=false) {
        controller?.abort();const request=new AbortController();controller=request;const active=++serial;
        const timeout=setTimeout(()=>request.abort(),10000);
        shell.setAttribute('aria-busy','true');byId('reportRefresh').disabled=true;
        if(changed)clear('Loading the selected report…');
        try {
            const response=await fetch('/api/v1/reports/snapshot?'+query(),{signal:request.signal,credentials:'omit',cache:'no-store'});
            if(!response.ok)throw Error('Reports unavailable');
            const data=await response.json();if(active!==serial)return;
            if(data.revision!==revision||unavailable){render(data);revision=data.revision;}
            byId('reportConnection').textContent='Connected · auto-refresh';shell.dataset.connection='online';
            byId('reportUpdated').textContent='Checked '+date(data.generated_at);
            byId('reportStatus').textContent=data.selection_required ? 'Choose a hospital to load its reports. No bed counts or charts are shown before selection.' : `Refreshes every 15 seconds. ${data.totals.current ? 'A recent report is available.' : 'Current availability is unknown.'} ${data.last_reported_at?'Latest eligible report: '+date(data.last_reported_at)+'.':'Charts appear only with eligible data; missing values are never replaced with made-up counts.'}`;
        } catch(error) {
            if(active!==serial)return;
            clear('Unable to load current data. Check the connection and use Refresh now.');byId('reportStatus').textContent='Reports could not be refreshed. Old values are hidden until a current response arrives.';
        } finally {clearTimeout(timeout);if(active===serial){shell.removeAttribute('aria-busy');byId('reportRefresh').disabled=false;}}
    }
    byId('reportFilters').addEventListener('submit',event=>{event.preventDefault();refresh();});
    fields.district.addEventListener('change',()=>{fields.hospital.value='';refresh(true);});
    byId('reportDemo')?.addEventListener('change',()=>refresh(true));
    for(const field of [fields.hospital,fields.ward])field.addEventListener('change',()=>refresh(true));
    setInterval(()=>{if(!document.hidden&&!shell.hasAttribute('aria-busy'))refresh();},15000);
    setInterval(()=>{if(expiresAt&&Date.now()/1000>=expiresAt){clear('A report expired. Fetching current data…');if(!document.hidden)refresh();}},1000);
    document.addEventListener('visibilitychange',()=>{if(!document.hidden)refresh();});
    document.addEventListener('healthscout:connection',event=>{if(event.detail?.available&&!document.hidden)refresh();});
    window.addEventListener('online',()=>refresh());window.addEventListener('offline',()=>{serial++;controller?.abort();clear('Offline. Reconnect to load current reports.');shell.removeAttribute('aria-busy');byId('reportRefresh').disabled=false;});
    refresh();
})();
