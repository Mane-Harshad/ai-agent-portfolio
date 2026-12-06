'use strict';
const $=id=>document.getElementById(id);
const el=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n};
function icon(name){const s=document.createElementNS('http://www.w3.org/2000/svg','svg');s.setAttribute('class','ico');s.setAttribute('aria-hidden','true');s.setAttribute('viewBox','0 0 24 24');const u=document.createElementNS(s.namespaceURI,'use');u.setAttribute('href','/assets/icons.svg#'+name);s.append(u);return s}
function decorate(root=document){root.querySelectorAll('[data-icon]').forEach(n=>{if(!n.firstChild)n.append(icon(n.dataset.icon))})}decorate();
function safeWebUrl(value){try{if(!/^https?:\/\//i.test(value))return null;const u=new URL(value);return ['http:','https:'].includes(u.protocol)&&u.hostname&&!u.username&&!u.password?u.href:null}catch{return null}}
function external(url,title){const a=el('a',title),href=safeWebUrl(url);if(href){a.href=href;a.target='_blank';a.rel='noopener noreferrer'}return a}
// Treat model output as text, never HTML. Only explicit HTTP(S) URLs become links.
function linkify(node,text){node.replaceChildren();let end=0;for(const match of text.matchAll(/https?:\/\/[^\s<>"'`]+/gi)){const raw=match[0];let url=raw.replace(/[.,;:!?]+$/,'');for(const [open,close] of [['(',')'],['[',']'],['{','}']]){while(url.endsWith(close)&&url.split(close).length>url.split(open).length)url=url.slice(0,-1)}node.append(document.createTextNode(text.slice(end,match.index)));if(safeWebUrl(url)){const a=external(url,url);a.className='inline-url';node.append(a,document.createTextNode(raw.slice(url.length)))}else node.append(document.createTextNode(raw));end=match.index+raw.length}node.append(document.createTextNode(text.slice(end)))}
function btn(name,label){const b=el('button',undefined,'icon-button');b.type='button';b.title=label;b.setAttribute('aria-label',label);b.append(icon(name));return b}
async function api(path,body){const r=await fetch('/api/'+path,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});if(!r.ok)throw new Error('Request failed');return r.json()}
let toastTimer;function toast(text){clearTimeout(toastTimer);$('toast').textContent=text;$('toast').hidden=false;toastTimer=setTimeout(()=>$('toast').hidden=true,2800)}
const pages={chat:['Campus Assistant','Find answers about your department.'],sources:['Knowledge Base','Explore curated summaries of public department resources and visit the original sources.'],help:['Help & Information','Find answers and guidance on using Campus Assistant.']};
let active='chat',busy=false,docs=null,loadingDocs=false,sourceError=false;
function menu(open,returnFocus=false){$('sidebar').classList.toggle('open',open);$('backdrop').hidden=!open;$('menu').setAttribute('aria-expanded',String(open));if(open)$('sidebar').querySelector('button').focus();else if(returnFocus)$('menu').focus()}
$('menu').onclick=()=>menu(!$('sidebar').classList.contains('open'));$('backdrop').onclick=()=>menu(false,true);document.addEventListener('keydown',e=>{if(e.key==='Escape'&&$('sidebar').classList.contains('open'))menu(false,true)});window.matchMedia('(min-width:761px)').addEventListener('change',e=>{if(e.matches)menu(false)});
function go(page){if(!pages[page])return;active=page;for(const b of document.querySelectorAll('.nav')){const current=b.dataset.tab===page;b.classList.toggle('active',current);if(current)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current')}for(const s of document.querySelectorAll('.tab'))s.hidden=s.id!==page;$('heading').textContent=pages[page][0];$('subtitle').textContent=pages[page][1];menu(false);$('main').scrollTop=0;if(page==='sources'){if(!docs)loadSources();else showOverview()}}
document.querySelectorAll('[data-tab],[data-go]').forEach(b=>b.onclick=()=>go(b.dataset.tab||b.dataset.go));
const faqItems=[...document.querySelectorAll('.faq-list details')];function openFaq(item){for(const other of faqItems)if(other!==item)other.open=false;item.open=true}for(const item of faqItems){item.addEventListener('toggle',()=>{if(item.open)for(const other of faqItems)if(other!==item)other.open=false})}
$('privacyLink').onclick=e=>{e.preventDefault();openFaq($('privacy-answer'));$('privacy-answer').scrollIntoView({block:'center',behavior:window.matchMedia('(prefers-reduced-motion:reduce)').matches?'auto':'smooth'});$('privacy-answer').querySelector('summary').focus()};
const welcome=$('chatlog').firstElementChild.cloneNode(true);function examples(){document.querySelectorAll('.example').forEach(b=>b.onclick=()=>{if(!busy){$('question').value=b.dataset.question;resize();$('askform').requestSubmit()}})}examples();
// Curated prompts map to the four existing public knowledge resources.
// Suggestions are entirely client-side; no extra model calls or stored history.
const questionPool = [
  ['D2','How long is the B.Tech IT degree?'],
  ['D3','Where is the project laboratory?'],
  ['D1',"What are the department's research areas?"],
  ['D4','What is the event management portal?'],
  ['D1','When did the IT department begin?'],
  ['D1','When did the autonomous B.Tech programme begin?'],
  ['D1','Who contributes to the curriculum design?'],
  ['D1','What is the published historical intake of the IT department?'],
  ['D1','Which professional bodies and councils does the department list?'],
  ['D1','What practical learning opportunities does the department emphasize?'],
  ['D1',"What is the department's vision and mission?"],
  ['D2','What is the B.Tech IT programme code?'],
  ['D2','What career paths are listed for IT graduates?'],
  ['D2','Which subjects are listed for semester III and IV?'],
  ['D2','Which subjects are listed for semester V and VI?'],
  ['D2','Which subjects are listed for semester VII and VIII?'],
  ['D3','Where is the Web Technology Laboratory?'],
  ['D3','Where is the Software Engineering Laboratory?'],
  ['D3','Where is the Database Management System Laboratory?'],
  ['D3','Where is the Advanced Computing Laboratory?'],
  ['D3','Where is the Computing Network and Communication Laboratory?'],
  ['D3','Where is the Advanced Programming Laboratory?'],
  ['D3','What equipment is listed in the project laboratory?'],
  ['D4','What is the student information portal?'],
  ['D4','Where can I find the data structures visualization tool?'],
  ['D4','Where can I find the IoT learning portal?']
].map(([source,question])=>({source,question}));
const questionKey=q=>q.toLowerCase().normalize('NFKC').replace(/[^\p{L}\p{N}]+/gu,' ').trim();
const askedQuestions=new Set(), shownSuggestions=new Set();
let relatedSources=new Set(), currentSuggestions=[], suggestionsExpanded=true, conversationStarted=false;
function updateSuggestionControls(){
  const remaining=questionPool.filter(item=>!askedQuestions.has(questionKey(item.question))).length;
  $('suggestions').hidden=!conversationStarted||remaining===0||currentSuggestions.length===0;
  $('suggestionList').hidden=!suggestionsExpanded;
  $('toggleSuggestions').setAttribute('aria-expanded',String(suggestionsExpanded));
  $('toggleSuggestions').setAttribute('aria-label',suggestionsExpanded?'Collapse suggested questions':'Expand suggested questions');
  $('moreQuestions').hidden=!suggestionsExpanded||remaining<=currentSuggestions.length;
  $('moreQuestions').disabled=busy;
  $('suggestionList').querySelectorAll('button').forEach(b=>b.disabled=busy);
}
function renderSuggestions(){
  const list=$('suggestionList');list.replaceChildren();
  for(const item of currentSuggestions){
    const b=el('button',undefined,'suggestion-chip');b.type='button';
    b.append(el('span',item.question),icon('arrow'));
    b.onclick=()=>{if(busy)return;$('question').value=item.question;resize();$('question').focus()};
    list.append(b);
  }
  list.scrollLeft=0;updateSuggestionControls();
}
function rotateSuggestions(){
  const available=questionPool.filter(item=>!askedQuestions.has(questionKey(item.question)));
  let unseen=available.filter(item=>!shownSuggestions.has(questionKey(item.question)));
  if(!unseen.length){shownSuggestions.clear();const current=new Set(currentSuggestions.map(item=>questionKey(item.question)));for(const key of current)shownSuggestions.add(key);unseen=available.filter(item=>!current.has(questionKey(item.question)));if(!unseen.length)unseen=available;}
  const related=unseen.filter(item=>relatedSources.has(item.source));
  const other=unseen.filter(item=>!relatedSources.has(item.source));
  // Prioritize up to two related prompts, leaving room for broader discovery.
  const chosen=related.slice(0,2);if(other.length)chosen.push(other.shift());
  for(const item of unseen){if(chosen.length>=3)break;if(!chosen.includes(item))chosen.push(item)}
  currentSuggestions=chosen;for(const item of chosen)shownSuggestions.add(questionKey(item.question));
  renderSuggestions();
}
function noteQuestion(q){conversationStarted=true;askedQuestions.add(questionKey(q));currentSuggestions=currentSuggestions.filter(item=>!askedQuestions.has(questionKey(item.question)));renderSuggestions()}
function noteSources(citations){relatedSources=new Set((citations||[]).map(c=>String(c.source_id||'').split('.')[0]).filter(id=>/^D[1-4]$/.test(id)))}
function resetSuggestions(){askedQuestions.clear();shownSuggestions.clear();relatedSources.clear();currentSuggestions=[];suggestionsExpanded=true;conversationStarted=false;renderSuggestions()}
$('moreQuestions').onclick=()=>{if(!busy)rotateSuggestions()};
$('toggleSuggestions').onclick=()=>{suggestionsExpanded=!suggestionsExpanded;updateSuggestionControls()};
updateSuggestionControls();
function resize(){const q=$('question');q.style.height='auto';q.style.height=Math.min(140,q.scrollHeight)+'px';$('send').disabled=busy||!q.value.trim()}
$('question').addEventListener('input',resize);resize();
function scrollChat(){$('chatlog').scrollTop=$('chatlog').scrollHeight}
function message(role,text){const outer=el('div',undefined,'message '+role);if(role==='assistant'){const img=el('img',undefined,'avatar');img.src='/assets/favicon.svg';img.alt='';outer.append(img)}const content=el('div',undefined,'message-content');content.append(el('div',role==='user'?'You':'Campus Assistant','sender'),el('div',text,'bubble'));outer.append(content);$('chatlog').append(outer);scrollChat();return content}
function state(content,status,label,symbol){const n=el('div',undefined,'response-state '+status);n.append(icon(symbol),el('span',label));content.insertBefore(n,content.querySelector('.bubble'))}
function citation(c){const card=el('div',undefined,'citation');const a=external(c.url,'');a.append(icon('file'),el('span',c.source||c.heading),icon('external'));card.append(a);if(c.heading&&c.heading!==c.source)card.append(el('small',c.heading));if(c.quote){const details=el('details',undefined,'citation-evidence'),summary=el('summary'),label=el('span','View supporting information'),quote=el('p');summary.append(label,icon('chevron'));linkify(quote,c.quote);details.append(summary,quote);details.addEventListener('toggle',()=>{label.textContent=details.open?'Hide supporting information':'View supporting information'});card.append(details)}return card}
function feedback(content,d,answer){const actions=el('div',undefined,'actions'),copy=btn('copy','Copy response'),up=btn('up','Helpful response'),down=btn('down','Flag for review'),note=el('span',undefined,'feedback-note');up.setAttribute('aria-pressed','false');down.setAttribute('aria-pressed','false');copy.onclick=async()=>{try{await navigator.clipboard.writeText(answer);toast('Response copied.')}catch{toast('Copy is unavailable in this browser.')}};let sent=false;async function rate(r,b){if(sent)return;up.disabled=down.disabled=true;try{await api('feedback',{rating:r,passage_ids:[...new Set((d.citations||[]).map(c=>c.source_id))]});sent=true;b.setAttribute('aria-pressed','true');note.textContent='Thank you for your feedback.'}catch{up.disabled=down.disabled=false;toast('Unable to save feedback. Please try again.')}}up.onclick=()=>rate('helpful',up);down.onclick=()=>rate('needs_review',down);actions.append(copy,up,down,note);content.append(actions)}
function friendlyError(content,q){state(content,'error','Temporarily unavailable','info');content.querySelector('.bubble').textContent='Unable to respond right now. Please try again.';const retry=el('button',undefined,'text-button refusal-link');retry.append(icon('refresh'),el('span','Try again'));retry.onclick=()=>{if(!busy){content.closest('.message').remove();ask(q,false)}};content.append(retry)}
async function ask(q,showUser=true){if(busy||!q.trim())return;busy=true;noteQuestion(q);resize();$('newChat').disabled=$('mobileNew').disabled=true;document.querySelector('.welcome')?.remove();if(showUser)message('user',q);const content=message('assistant','');const bubble=content.querySelector('.bubble');const loader=el('div',undefined,'loading'),dots=el('span',undefined,'dots');dots.setAttribute('aria-hidden','true');dots.append(el('i'),el('i'),el('i'));loader.append(dots,el('span','Finding relevant information...'));bubble.append(loader);try{const d=await api('ask',{question:q});if(d.status==='error'){friendlyError(content,q)}else if(d.status==='answered'){noteSources(d.citations);linkify(bubble,d.answer);state(content,'answered','Based on department resources','check');if(d.citations?.length){const list=el('div',undefined,'citation-list');list.append(el('div',d.citations.length===1?'Source':'Sources','citation-label'));for(const c of d.citations)list.append(citation(c));content.append(list)}feedback(content,d,d.answer)}else if(d.status==='refused'){noteSources([]);bubble.textContent="I don't know. I couldn't find enough information in the available department resources to answer that question.";state(content,'refused','Information unavailable','info');const a=external('https://department.kjsieit.in/it/home.php','Visit the department website');a.className='text-button refusal-link';a.append(icon('external'));content.append(a);feedback(content,d,bubble.textContent)}else{friendlyError(content,q)}}catch{friendlyError(content,q)}finally{busy=false;rotateSuggestions();$('newChat').disabled=$('mobileNew').disabled=false;resize();scrollChat();if(active==='chat'&&window.innerWidth>760)$('question').focus()}}
$('askform').onsubmit=e=>{e.preventDefault();if(busy)return;const q=$('question').value.trim();if(!q)return;$('question').value='';ask(q)};$('question').onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();if(!busy&&$('question').value.trim())$('askform').requestSubmit()}};
function newChat(){if(busy)return;go('chat');$('chatlog').replaceChildren(welcome.cloneNode(true));examples();resetSuggestions();$('question').value='';resize();if(window.innerWidth>760)$('question').focus()}$('newChat').onclick=$('mobileNew').onclick=newChat;
const resourceMeta={D1:['building','Programme history, research and curriculum.','About the IT Department'],D2:['graduation','Degree and academic information.','B.Tech IT Programme'],D3:['flask','Laboratories, equipment and facilities.','Department Infrastructure'],D4:['globe','Digital resources and platforms.','Departmental Portals']};
function resourceTitle(d){return resourceMeta[d.id]?.[2]||d.title}
function match(s,q){return (s.heading+' '+s.text).toLowerCase().includes(q)}
function showOverview(){ $('resourceOverview').hidden=false;$('resourceDetail').hidden=true;renderResources() }
function renderResources(){if(!docs)return;const q=$('search').value.trim().toLowerCase(),list=$('sourceList');list.replaceChildren();for(const d of docs){const [ico,desc]=resourceMeta[d.id]||['file','Explore department information.'];const entire=(d.title+' '+resourceTitle(d)+' '+desc).toLowerCase().includes(q);const sections=entire?d.sections:d.sections.filter(s=>match(s,q));if(!sections.length)continue;const b=el('button',undefined,'resource-card');const tile=el('span',undefined,'icon-tile');tile.append(icon(ico));const foot=el('span',undefined,'resource-foot');foot.append(el('span','Explore resource'),icon('arrow'));b.append(tile,el('h3',resourceTitle(d)),el('p',desc),el('span',`${sections.length} ${q?'matching ':''}${sections.length===1?'topic':'topics'}`,'match'),foot);b.onclick=()=>detail(d,sections);list.append(b)}if(!list.childElementCount){const n=el('div',undefined,'empty');n.append(icon('search'),el('h3','No matching resources'),el('p','Try a different keyword.'));list.append(n)}}
function detail(d,sections){$('resourceOverview').hidden=true;const root=$('resourceDetail');root.hidden=false;root.replaceChildren();const back=el('button',undefined,'text-button');back.append(icon('back'),el('span','All resources'));back.onclick=()=>{showOverview();$('search').focus()};const panel=el('article',undefined,'detail-panel');panel.append(el('h2',resourceTitle(d)),el('p',`Source: K J Somaiya Institute of Technology · Reviewed ${d.accessed}`));const a=external(d.url,'Visit original source');a.className='text-button';a.append(icon('external'));panel.append(a,el('h3','Explore topics','topic-heading'));const topics=el('div',undefined,'topic-list');for(const s of sections){const det=el('details'),summary=el('summary',s.heading);summary.append(icon('chevron'));const excerpt=el('p');linkify(excerpt,s.text);det.append(summary,excerpt);topics.append(det)}panel.append(topics);root.append(back,panel);back.focus({preventScroll:true});$('main').scrollTop=0}
$('search').oninput=renderResources;
async function loadSources(){if(loadingDocs)return;loadingDocs=true;sourceError=false;try{docs=await api('sources');$('docCount').textContent=docs.length;$('topicCount').textContent=docs.reduce((a,d)=>a+d.sections.length,0);showOverview()}catch{sourceError=true;const list=$('sourceList'),retry=el('button','Try again','primary');retry.onclick=loadSources;const n=el('div',undefined,'empty');n.append(el('h3','Unable to load resources'),el('p','Please try again.'),retry);list.replaceChildren(n)}finally{loadingDocs=false}}
