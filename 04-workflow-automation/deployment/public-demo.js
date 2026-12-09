'use strict';
// Loaded only by the static deployment build, never by the local FastAPI page.
window.workflowPublicDemo=(()=>{
  let baseline, token=null, status='connecting', pending=null, generation=0;
  const load=fetch('/demo-assets/state.json').then(r=>{if(!r.ok)throw Error('Recorded example is unavailable.');return r.json()}).then(s=>(baseline=s,s));
  const sleep=ms=>new Promise(r=>setTimeout(r,ms));
  function updateStatus(){let el=document.querySelector('#public-demo-status');if(!el)return;el.textContent=status==='ready'?'Live checks available':status==='connecting'?'Connecting to live checks':'Live checks unavailable';el.dataset.status=status;let retry=document.querySelector('#public-demo-reconnect');if(retry)retry.hidden=status!=='offline';}
  async function remote(path,body,timeout=20000){
    const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),timeout);
    try{
      const headers={Accept:'application/json'};if(token)headers['X-Demo-Session']=token;if(body!==undefined)headers['Content-Type']='application/json';
      const r=await fetch(path,{method:body===undefined?'GET':'POST',headers,body:body===undefined?undefined:JSON.stringify(body),signal:controller.signal,cache:'no-store'});
      const content=r.headers.get('content-type')||'';
      if(!content.includes('application/json')){const e=Error('Live checks are starting or unavailable. Recorded results remain available.');e.connection=true;throw e;}
      const data=await r.json();if(!r.ok){if(r.status===401)token=null;throw Error(typeof data.detail==='string'?data.detail:'Live demo request rejected. Check the supplied values.');}return data;
    }catch(e){if(e.name==='AbortError'||e instanceof TypeError){const err=Error('Live service is unavailable or taking longer than expected. Please reconnect.');err.connection=true;throw err;}throw e;}finally{clearTimeout(timer);}
  }
  async function connect(){
    let id=++generation;status='connecting';updateStatus();
    for(const wait of [0,2000,4000,8000,12000,15000]){
      if(wait)await sleep(wait);if(id!==generation)return;
      try{let d=await remote('/api/health',undefined,12000);if(d.status!=='ready'||d.mode!=='public-demo'||d.ai_enabled!==false)throw Error('Invalid demo backend');if(id!==generation)return;status='ready';updateStatus();if(typeof render==='function')render();return;}catch(e){}
    }
    if(id===generation){status='offline';updateStatus();if(typeof render==='function')render();}
  }
  async function api(path,body){
    let saved=await load;
    if(body===undefined&&path==='/api/state'){
      if(!token)return structuredClone(saved);
      try{return await remote(path);}catch(e){if(!token){if(typeof toast==='function')toast(e.message,true);return structuredClone(saved);}if(e.connection){status='offline';updateStatus();if(typeof render==='function')render();}throw e;}
    }
    if(body===undefined&&/^\/api\/run\/[^/]+\/records(?:\?row=\d+)?$/.test(path)){
      const id=path.split('/')[3];if(id!==saved.runs[0].id&&!S?.runs.some(r=>r.id===id&&r.demo_session))throw Error('Run not found.');
      const row=new URLSearchParams(path.split('?')[1]||'').get('row');let rows=saved.rows.filter(r=>row===null||r.row===Number(row));if(!rows.length)throw Error('Source record not found.');return structuredClone({rows,validation:saved.validation.filter(e=>row===null||e.row===Number(row))});
    }
    if(body===undefined)throw Error('This operation is not available in the public demo.');
    if(!/^\/api\/run(?:\/[^/]+\/(?:note|approve|exception\/[^/]+))?$/.test(path))throw Error('This operation is restricted in the public demo.');
    if(status!=='ready')throw Error('Live checks are not ready. You can still explore recorded results.');
    try{if(!token){if(path!=='/api/run')throw Error('The recorded workflow is read-only. Run a new check first.');if(!pending)pending=remote('/api/session',{}).then(d=>{token=d.token;}).finally(()=>{pending=null});await pending;}
    return await remote(path,body);}catch(e){if(e.connection){status='offline';updateStatus();if(typeof render==='function')render();}if(!token&&typeof refresh==='function')await refresh();throw e;}
  }
  function ui(){
    if(!baseline)return;
    let note=document.querySelector('#public-demo-banner');
    if(!note){note=document.createElement('div');note.id='public-demo-banner';note.className='public-demo-banner';note.innerHTML='<div><strong>Interactive demo</strong><small id="public-demo-description"></small></div><div class="public-demo-connection"><span id="public-demo-status" role="status"></span><button id="public-demo-reconnect" class="secondary" type="button" hidden>Retry connection</button></div>';document.querySelector('#view').before(note);note.querySelector('button').addEventListener('click',connect);}
    const r=typeof current==='function'?current():null, isSession=Boolean(r?.demo_session);
    note.querySelector('#public-demo-description').textContent=isSession?'Temporary synthetic workflow. Changes and approval are confined to this session; saved reports remain unchanged.':'Recorded results from a completed workflow. Explore freely, or run a new deterministic check on the sample. No external AI or uploads.';
    updateStatus();
    document.querySelectorAll('[data-action="import"],[data-action="retry"]').forEach(b=>{b.disabled=true;b.title='Not available in the public demo.';});
    const mode=document.querySelector('#mode');if(mode){mode.value='local';mode.querySelector('option[value="live"]')?.remove();mode.disabled=true;}
    const confirm=document.querySelector('#confirm-ai');if(confirm)confirm.closest('label').hidden=true;
    document.querySelectorAll('[data-action="run"]').forEach(b=>{b.disabled=status!=='ready';if(b.disabled)b.title='Live checks are connecting or unavailable.';});
    document.querySelectorAll('[data-action="disposition"],[data-action="save-note"],[data-action="approve"],#report-text,#approve-confirm').forEach(b=>{if(!isSession||status!=='ready'){b.disabled=true;b.title='Recorded results are read-only; run a new workflow to try review and approval.';}});
    if(isSession){const check=document.querySelector('#approve-confirm');if(check&&check.parentElement){const text=[...check.parentElement.childNodes].find(n=>n.nodeType===3);if(text)text.textContent=' I reviewed this synthetic demo report and approve it for this temporary session.';}}
    document.querySelectorAll('a[href^="/api/"]').forEach(a=>{
      const href=a.getAttribute('href');if(href==='/api/sample')a.href='/demo-assets/inventory_operations.xlsx';else if(href==='/api/template')a.href='/demo-assets/inventory_template.xlsx';else if(href.startsWith('/api/run/')){const parts=href.split('/');if(parts[3]===baseline.runs[0].id&&['pdf','xlsx','md'].includes(parts[5])){a.href='/demo-assets/operations-report.'+parts[5];a.download='operations-report.'+parts[5];}else{a.removeAttribute('href');a.setAttribute('aria-disabled','true');a.title='Only recorded approved reports can be downloaded in this public demo.';}}});
    if(isSession&&document.querySelector('#report-text')){let el=document.querySelector('#view .report');if(el&&!el.querySelector('.demo-report-warning')){let p=document.createElement('p');p.className='demo-report-warning warning-note';p.textContent='Session preview only. Download the original approved report from the recorded workflow.';el.prepend(p);}}
  }
  // Prevent the local report input handler from restoring a restricted export link.
  document.addEventListener('input',e=>{if(e.target.id==='report-text')queueMicrotask(ui);});
  connect();return {api,ui};
})();
