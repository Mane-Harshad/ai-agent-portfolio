'use strict';
// Loaded only by the static deployment build, never by the local FastAPI page.
window.workflowPublicDemo=(()=>{
  let baseline, token=null, status='connecting', pending=null, generation=0, aiEnabled=false;
  const load=fetch('/demo-assets/state.json').then(r=>{if(!r.ok)throw Error('Recorded example is unavailable.');return r.json()}).then(s=>(baseline=s,s));
  const sleep=ms=>new Promise(r=>setTimeout(r,ms));
  function updateStatus(){let el=document.querySelector('#public-demo-status');if(!el)return;el.textContent=status==='ready'?'Live checks available':status==='connecting'?'Connecting to live checks':'Live checks unavailable';el.dataset.status=status;let retry=document.querySelector('#public-demo-reconnect');if(retry)retry.hidden=status!=='offline';}
  async function remote(path,body,timeout=20000){
    const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),timeout);
    try{
      const headers={Accept:'application/json'};if(token)headers['X-Demo-Session']=token;if(body!==undefined&&!(body instanceof FormData))headers['Content-Type']='application/json';
      const r=await fetch(path,{method:body===undefined?'GET':'POST',headers,body:body===undefined?undefined:body instanceof FormData?body:JSON.stringify(body),signal:controller.signal,cache:'no-store'});
      const content=r.headers.get('content-type')||'';
      if(!content.includes('application/json')){const e=Error('Live checks are starting or unavailable. Recorded results remain available.');e.connection=true;throw e;}
      const data=await r.json();if(!r.ok){if(r.status===401)token=null;throw Error(typeof data.detail==='string'?data.detail:'Live demo request rejected. Check the supplied values.');}return data;
    }catch(e){if(e.name==='AbortError'||e instanceof TypeError){const err=Error('Live service is unavailable or taking longer than expected. Please reconnect.');err.connection=true;throw err;}throw e;}finally{clearTimeout(timer);}
  }
  async function connect(){
    let id=++generation;status='connecting';updateStatus();
    for(const wait of [0,2000,4000,8000,12000,15000]){
      if(wait)await sleep(wait);if(id!==generation)return;
      try{let d=await remote('/api/health',undefined,12000);if(d.status!=='ready'||d.mode!=='public-demo'||typeof d.ai_enabled!=='boolean'||d.api_version!==2)throw Error('Invalid demo backend');if(id!==generation)return;aiEnabled=d.ai_enabled;status='ready';updateStatus();if(typeof render==='function')render();return;}catch(e){}
    }
    if(id===generation){status='offline';updateStatus();if(typeof render==='function')render();}
  }
  async function api(path,body){
    let saved=await load;
    if(body===undefined&&path==='/api/state'){
      if(!token)return structuredClone(saved);
      try{return await remote(path);}catch(e){if(!token){snapshotRows=null;reportText=null;if(typeof toast==='function')toast(e.message,true);return structuredClone(saved);}if(e.connection){status='offline';updateStatus();if(typeof render==='function')render();}throw e;}
    }
    if(body===undefined&&/^\/api\/run\/[^/]+\/records(?:\?row=\d+)?$/.test(path)){
      const id=path.split('/')[3];
      if(id!==saved.runs[0].id){if(!token)throw Error('Start a new session to inspect your workflow.');return remote(path);}
      const row=new URLSearchParams(path.split('?')[1]||'').get('row');let rows=saved.rows.filter(r=>row===null||r.row===Number(row));if(!rows.length)throw Error('Source record not found.');return structuredClone({rows,validation:saved.validation.filter(e=>row===null||e.row===Number(row))});
    }
    if(body===undefined)throw Error('This operation is not available in the public demo.');
    if(path!=='/api/import'&&!/^\/api\/run(?:\/[^/]+\/(?:note|approve|exception\/[^/]+))?$/.test(path))throw Error('This operation is restricted in the public demo.');
    if(status!=='ready')throw Error('Live checks are not ready. You can still explore recorded results.');
    try{if(!token){if(path!=='/api/run'&&path!=='/api/import')throw Error('The recorded workflow is read-only. Run a new check first.');if(!pending)pending=remote('/api/session',{}).then(d=>{token=d.token;}).finally(()=>{pending=null});await pending;}
    return await remote(path,body,path==='/api/import'?40000:20000);}catch(e){if(e.connection){status='offline';updateStatus();if(typeof render==='function')render();}if(!token&&typeof refresh==='function'){snapshotRows=null;reportText=null;await refresh();}throw e;}
  }
  function ui(){
    if(!baseline)return;
    let note=document.querySelector('#public-demo-banner');
    if(!note){note=document.createElement('div');note.id='public-demo-banner';note.className='public-demo-banner';note.innerHTML='<div><strong>Interactive demo</strong><small id="public-demo-description"></small></div><div class="public-demo-connection"><span id="public-demo-status" role="status"></span><button id="public-demo-reconnect" class="secondary" type="button" hidden>Retry connection</button></div>';document.querySelector('#view').before(note);note.querySelector('button').addEventListener('click',connect);}
    const r=typeof current==='function'?current():null, isSession=Boolean(r?.demo_session);
    note.querySelector('#public-demo-description').textContent=isSession?'Temporary workflow. Your imported records and reviews are isolated; download approved reports before leaving.':'Explore recorded results, or import a permitted spreadsheet and run a new workflow once connected. Use only non-confidential data.';
    updateStatus();
    document.querySelectorAll('[data-action="import"]').forEach(b=>{b.disabled=status!=='ready'||Boolean(running());if(b.disabled)b.title='Connect to live checks and finish any running workflow first.';});
    document.querySelectorAll('[data-action="retry"]').forEach(b=>{b.disabled=true;b.title='Start a new workflow from Configure workflow.';});
    const mode=document.querySelector('#mode');if(mode){const option=mode.querySelector('option[value="live"]');if(option){option.disabled=!aiEnabled;option.textContent=aiEnabled?'AI-assisted tool execution':'AI-assisted tool execution (not configured)';}if(!aiEnabled){live=false;mode.value='local';}mode.disabled=status!=='ready';}
    const confirm=document.querySelector('#confirm-ai');if(confirm)confirm.closest('label').hidden=!aiEnabled;
    document.querySelectorAll('[data-action="run"]').forEach(b=>{b.disabled=status!=='ready'||Boolean(running());if(b.disabled)b.title='Live checks are connecting, unavailable or busy.';});
    document.querySelectorAll('[data-action="disposition"],[data-action="save-note"],[data-action="approve"],#report-text,#approve-confirm').forEach(b=>{if(!isSession||status!=='ready'){b.disabled=true;b.title='Recorded results are read-only; run a new workflow to try review and approval.';}});
    if(isSession){const check=document.querySelector('#approve-confirm');if(check&&check.parentElement){const text=[...check.parentElement.childNodes].find(n=>n.nodeType===3);if(text)text.textContent=' I reviewed the findings and status note and approve this report for my temporary session.';}}
    document.querySelectorAll('a[href^="/api/"]').forEach(a=>{
      const href=a.getAttribute('href');if(href==='/api/sample')a.href='/demo-assets/inventory_operations.xlsx';else if(href==='/api/template')a.href='/demo-assets/inventory_template.xlsx';else if(href.startsWith('/api/run/')){const parts=href.split('/');if(parts[3]===baseline.runs[0].id&&['pdf','xlsx','md'].includes(parts[5])){a.href='/demo-assets/operations-report.'+parts[5];a.download='operations-report.'+parts[5];}else if(status!=='ready'){a.removeAttribute('href');a.setAttribute('aria-disabled','true');a.title='Connect to live checks to download your approved report.';}}});
    if(page==='help'){
      const texts={'What files are supported?':'Excel (.xlsx) and UTF-8 CSV, up to 2 MB, 500 data rows and 40 columns. Use the template. Formulas are never executed. Additional workbook and session limits apply.', 'How is my information handled?':'Uploaded data is temporary server-side session data. Never submit personal or confidential information. AI mode sends aggregate metrics and limited structured findings to Gemini, not raw cell text. Sessions expire after inactivity or server restart. Reloading discards access to the previous session. Download approved reports before leaving. Provider terms apply.', 'What happens if AI is unavailable?':'Required deterministic checks still run if the AI service fails during processing. A local note is labelled separately. If AI is disabled or its usage limit is reached, choose local deterministic checks. Start a new workflow if a run is incomplete.'};
      document.querySelectorAll('.faq details').forEach(d=>{const q=d.querySelector('summary').textContent.trim();if(texts[q])d.querySelector('p').textContent=texts[q];});
    }

  }
  // Authenticated downloads use a private header, never a token in the URL.
  document.addEventListener('click',async e=>{
    const a=e.target.closest('a[href]');if(!a)return;const href=a.getAttribute('href');
    if(href==='/api/template'||href==='/api/sample'){e.preventDefault();location.href='/demo-assets/'+(href.endsWith('template')?'inventory_template.xlsx':'inventory_operations.xlsx');return;}
    if(!/^\/api\/run\/[^/]+\/export\/(pdf|xlsx|md)$/.test(href))return;
    e.preventDefault();if(!token||status!=='ready'){toast('Connect to your temporary session first.',true);return;}
    const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),40000);
    try{const res=await fetch(href,{headers:{'X-Demo-Session':token},cache:'no-store',signal:controller.signal});if(!res.ok){const d=await res.json().catch(()=>({}));throw Error(typeof d.detail==='string'?d.detail:'Report download failed.');}const format=href.split('/').pop(),mime=res.headers.get('content-type')||'';if(!mime.includes({pdf:'application/pdf',xlsx:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',md:'text/markdown'}[format]))throw Error('Report service is unavailable. Try again.');const url=URL.createObjectURL(await res.blob()),link=document.createElement('a');link.href=url;link.download='operations-'+href.split('/')[3]+'.'+format;document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);}
    catch(err){toast(err.name==='AbortError'?'Report download timed out. Please retry.':err.message,true);}finally{clearTimeout(timer);}
  });
  // Preserve approval-sensitive export links after local report input events.
  document.addEventListener('input',e=>{if(e.target.id==='report-text')queueMicrotask(ui);});
  connect();return {api,ui};
})();
