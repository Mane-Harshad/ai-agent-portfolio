'use strict';
(()=>{
  const delay=ms=>new Promise(r=>setTimeout(r,ms));
  const original=fetch('/demo-data/recorded.json').then(r=>{if(!r.ok)throw Error('Recorded research unavailable.');return r.json()});
  let token=null,health=null,connecting=false,everSession=false,expired=false;
  const status=(text,ready=false)=>{let e=document.getElementById('public-status');if(e){e.textContent=text;e.dataset.ready=String(ready)}};
  async function remote(path,method='GET',body,timeout=12000){
    const headers={};if(token)headers['X-Demo-Session']=token;
    const options={method,headers,cache:'no-store',signal:AbortSignal.timeout(timeout)};
    if(body instanceof FormData)options.body=body;else if(body!==undefined){headers['Content-Type']='application/json';options.body=JSON.stringify(body)}
    let r;try{r=await fetch('/api'+path,options)}catch{throw Error('Live services are connecting or temporarily unavailable. Recorded research remains available.')}
    if(r.status===401&&token){token=null;expired=true;status('Session expired — reload to begin again');throw Error('Your temporary session expired. Reload to begin again.');}
    if(!r.ok){let d;try{d=await r.json()}catch{}throw Error(typeof d?.detail==='string'?d.detail:'Live service is temporarily unavailable. Try again.');}
    return r;
  }
  async function connect(){if(connecting||token||expired)return;connecting=true;
    try{health=await (await remote('/health')).json();if(health.mode!=='public-demo'||health.api_version!==1)throw Error('Backend not ready');
      let r=await (await remote('/session','POST')).json();if(!r.token)throw Error('Session unavailable');token=r.token;everSession=true;status(health.ai_enabled?'Live research available':'Live workspace available · AI not configured',true);
    }catch{status('Connecting to live research · recorded results available');}finally{connecting=false;}
  }
  async function loop(){if(token||expired)return;await connect();if(!token&&!expired)setTimeout(loop,6000)}
  document.addEventListener('DOMContentLoaded',loop,{once:true});
  window.researchPublicApi=async(path,method='GET',body)=>{
    if(method==='GET'&&!token&&!everSession){let p=await original;if(path==='/projects')return [structuredClone(p)];if(path==='/sources')return structuredClone(p.sources);if(path==='/projects/'+p.id)return structuredClone(p)}
    if(!token)throw Error(expired?'Session expired. Reload to begin again.':'Live research is connecting. You can explore recorded results while it starts.');
    const r=await remote(path,method,body);let data=await r.json();
    if(data.job_id){const until=Date.now()+300000;while(Date.now()<until){await delay(1500);let j;try{j=await (await remote('/jobs/'+data.job_id)).json()}catch(e){if(expired)throw e;continue}if(j.status==='completed')return j.result;if(j.status==='failed')throw Error(j.detail||'AI processing failed.')}throw Error('Research is still processing. Reload after a short interval to inspect results.');}return data;
  };
  document.addEventListener('click',async e=>{const a=e.target.closest('a[href^="/api/projects/"]');if(!a)return;const m=a.getAttribute('href').match(/^\/api\/projects\/([^/]+)\/export\/(pdf|md)$/);if(!m)return;e.preventDefault();
    try{let p=await original;if(m[1]===p.id){const link=document.createElement('a');link.href='/demo-data/market-brief.'+m[2];link.download='market-brief.'+m[2];link.click();return;}if(!token)throw Error('Live session unavailable. Reload and try again.');const r=await remote('/projects/'+encodeURIComponent(m[1])+'/export/'+m[2]);const url=URL.createObjectURL(await r.blob());const link=document.createElement('a');link.href=url;link.download='market-brief.'+m[2];link.click();setTimeout(()=>URL.revokeObjectURL(url),30000)}catch(err){window.dispatchEvent(new CustomEvent('public-demo-error',{detail:err.message}))}
  });
})();
