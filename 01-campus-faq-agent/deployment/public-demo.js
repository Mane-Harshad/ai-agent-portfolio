'use strict';
// Static source browsing stays independent of the Python service.
(() => {
  const status = document.getElementById('publicStatus');
  let connection = null;
  const sleep = ms => new Promise(resolve => setTimeout(resolve,ms));
  const setStatus = (text,ready=false) => {status.textContent=text;status.dataset.ready=String(ready)};
  async function request(path,body,timeout=18000){
    const response=await fetch(path,{cache:'no-store',signal:AbortSignal.timeout(timeout),...(body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})});
    if(!response.ok){
      if(response.status===429)throw new Error('The assistant is busy or the public usage allowance has been reached. Please try later.');
      const e=new Error('Unable to respond right now. Please try again.');e.status=response.status;throw e;
    }
    return response.json();
  }
  function connect(){
    if(connection)return connection;
    connection=(async()=>{
      setStatus('Connecting to the assistant…');
      const until=Date.now()+125000;
      while(Date.now()<until){
        try{
          const h=await request('/api/health',undefined,15000);
          if(h.status==='ready'&&h.mode==='public-demo'&&h.retrieval==='quantized-minilm-onnx'){
            if(h.ai_enabled){setStatus('Assistant available',true);return true}
            setStatus('Live answering unavailable · Browse the knowledge base');return false;
          }
        }catch{/* A sleeping backend may send HTML or time out. */}
        await sleep(2500);
      }
      setStatus('Assistant temporarily unavailable · Browse the knowledge base');return false;
    })().finally(()=>{connection=null});
    return connection;
  }
  window.campusPublicApi=async(path,body)=>{
    if(path==='sources')return request('/assets/sources.json');
    if(path==='ask'){
      if(!await connect())throw new Error('Live answering is temporarily unavailable. You can still browse the knowledge base.');
      const job=await request('/api/ask',body);
      if(job.state==='complete')return job.result;
      if(job.state!=='pending'||!/^[-_A-Za-z0-9]{43}$/.test(job.job_id))throw new Error('Unable to start an answer. Please try again.');
      const deadline=Date.now()+360000;
      while(Date.now()<deadline){
        await sleep(2000);
        let result;
        try{result=await request('/api/answers/'+job.job_id,undefined,12000)}catch(e){if(e.status===404)throw new Error('This answer request expired or the backend restarted. Please try again.');continue}
        if(result.state==='complete')return result.result;
      }
      throw new Error('The answer could not be retrieved in time. Please try again later.');
    }
    if(path==='feedback')return request('/api/feedback',body);
    throw new Error('Unsupported request.');
  };
  connect();
})();
