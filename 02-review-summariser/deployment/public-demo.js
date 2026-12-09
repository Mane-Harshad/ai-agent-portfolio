'use strict';
(()=>{
 const native=window.fetch.bind(window);let token=null,sessionPromise=null,connected=false,ai=false,checking=false;let snapshotPromise=native('/demo-data/sample.json',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error('Example unavailable');return r.json()});
 const indicator=()=>document.getElementById('public-status');
 function update(text,ready=false){const e=indicator();if(e){e.textContent=text;e.dataset.ready=String(ready)}}
 async function request(url,init={},timeout=18000){const c=new AbortController();const t=setTimeout(()=>c.abort(),timeout);try{let r=await native(url,{...init,signal:c.signal,cache:'no-store'});return r}finally{clearTimeout(t)}}
 async function json(r){let d;try{d=await r.json()}catch{throw Error('Live service is starting or unavailable. Try again shortly.')}if(!r.ok)throw Error(typeof d.detail==='string'?d.detail:'Request failed. Try again.');return d}
 async function health(){if(checking)return;checking=true;try{let d=await json(await request('/api/health'));if(d.status!=='ready'||d.mode!=='public-demo'||d.api_version!==1)throw Error('Backend not ready');connected=true;ai=d.ai_enabled;update(ai?'Live analysis available':'Connected · live AI is not configured',true)}catch{connected=false;update('Connecting to live analysis · example available');}finally{checking=false}}
 // Finite retry window; no artificial keep-alive after connection.
 (async()=>{for(let i=0;i<8&&!connected;i++){await health();if(!connected)await new Promise(r=>setTimeout(r,5000))}if(!connected)update('Live analysis unavailable · example available')})();
 async function ensure(){if(token)return token;if(!sessionPromise){sessionPromise=(async()=>{if(!connected)await health();if(!connected)throw Error('Live service is starting. Explore the example and try again shortly.');let d=await json(await request('/api/session',{method:'POST'}));token=d.token;return token})().finally(()=>{sessionPromise=null})}return sessionPromise}
 async function remote(path,method='GET',body){let t=await ensure();const headers={'X-Demo-Session':t};if(!(body instanceof FormData))headers['Content-Type']='application/json';return request('/api/'+path,{method,headers,body:body===undefined?undefined:body instanceof FormData?body:JSON.stringify(body)})}
 window.reviewPublicApi=async(path,method='GET',body)=>{
  if(!token&&method==='GET'){if(path==='state')return structuredClone(await snapshotPromise);if(/^reviews\/[^/]+\/history$/.test(path))return []}
  let d=await json(await remote(path,method,body));if(!d.job_id)return d;
  for(let i=0;i<120;i++){await new Promise(r=>setTimeout(r,1500));let j=await json(await remote('jobs/'+encodeURIComponent(d.job_id)));if(j.status==='completed')return j.result;if(j.status==='failed')throw Error(j.detail||'AI operation failed.')}throw Error('The operation is still running. Refresh the current state before retrying.');
 };
 window.reviewPublicExport=()=>remote('export');
 document.getElementById('reset-sample').addEventListener('click',async()=>{if(typeof busy!=='undefined'&&(busy||!canLeave()))return;if(!confirm('Replace your temporary collection with unanalysed fictional reviews?'))return;const b=document.getElementById('reset-sample');b.disabled=true;try{let s=await window.reviewPublicApi('reset-sample','POST');go('reviews');accept(s);notice('Fictional sample loaded. Review privacy and analyse to try the live AI pipeline.')}catch(e){notice(e.message,true)}finally{b.disabled=false}});
})();
