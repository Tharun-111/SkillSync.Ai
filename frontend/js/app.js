/* ===== Actions ===== */
async function setA(p){const n=await api.setAuto(p);if(n)toast('Recorded '+n+' practice application'+(n>1?'s':''));else if(p.on===false)toast('Auto-apply paused');route()}
async function applyJ(t){await api.apply(t);toast('Practice application recorded');route()}
async function withdraw(i){await api.withdraw(i);toast('Practice application withdrawn');route()}
async function saveP(e){e.preventDefault();try{await api.saveMe(Object.fromEntries(new FormData(e.target)));toast('Profile saved')}catch(x){toast(x.message)}return false}
async function addEv(e){e.preventDefault();try{const r=await api.addEvidence(Object.fromEntries(new FormData(e.target)));toast(r.st=='Verified'?'Evidence analyzed'+(r.auto?` · recorded ${r.auto} practice applications`:''):'Evidence added for review');route()}catch(x){toast(x.message)}return false}
async function setT(r){await api.setTarget(r);toast('Target set: '+r);go('gaps')}
async function sub(id,b){const url=$('repo').value.trim();if(!url){toast('Add a repository link first');return}b.disabled=true;b.textContent='Evaluating your solution…';try{await api.submit(id,{repo_url:url,notes:$('notes').value});go('evaluation/'+id)}catch(e){toast(e.message);b.disabled=false;b.textContent='Submit solution'}}
async function runResume(f){if(!f)return;const el=$('rs'),st=['Uploading file','Extracting text','Identifying skills','Linking to your skill profile'];const req=api.uploadResume(f).catch(e=>e);for(let i=0;i<st.length;i++){el.innerHTML='<h2>Analyzing '+escapeHtml(f.name)+'</h2><ul class="steps">'+st.map((x,j)=>`<li class="${j<i?'done':j==i?'cur':''}">${j<i?'✓':j==i?'…':'○'} ${x}</li>`).join('')+'</ul>';await wait(0,500)}
const r=await req;if(r instanceof Error){el.innerHTML=`<h2>Could not analyze</h2><p class="mu">${escapeHtml(r.message)}</p>`;return}
el.innerHTML=r.skills.length?`<h2>Skills found in ${escapeHtml(r.file)}</h2>${chips(r.skills.map(s=>s.n))}<p class="mu sm" style="margin:12px 0">Resume claims count as low-strength evidence. Add GitHub projects or complete challenges to verify them.</p><a class="btn" href="#/skills">View skill intelligence</a>`:`<h2>No known skills found</h2><p class="mu sm">Try a text-based resume that names your tools and technologies.</p>`}
async function login(e){e.preventDefault();const f=Object.fromEntries(new FormData(e.target)),reg=e.target.dataset.next=='profile';try{const r=await(reg?api.register(f):api.login(f));setToken(r.token);go(e.target.dataset.next)}catch(x){toast(x.message)}return false}
async function saveOpportunity(e){
  e.preventDefault();
  const form=e.target, submit=form.querySelector('button[type="submit"]');
  submit.disabled=true;
  try{
    await api.saveOpportunity(form.dataset.recordId,Object.fromEntries(new FormData(form)));
    toast('Opportunity saved to your tracker');
    go('tracker');
    if(!form.dataset.recordId)route();
  }catch(error){toast(error.message)}
  finally{submit.disabled=false}
  return false
}
async function removeOpportunity(id,button){
  if(!confirm('Remove this opportunity from your private tracker?'))return;
  button.disabled=true;
  try{await api.removeOpportunity(id);toast('Opportunity removed');route()}
  catch(error){toast(error.message);button.disabled=false}
}
let demoMode=false;
async function startDemo(e){
  e.preventDefault();
  const button=e.target.querySelector('button[type="submit"]');
  button.disabled=true;
  try{const session=await api.startDemo();setToken(session.token);go('dashboard')}
  catch(error){toast(error.message)}
  finally{button.disabled=false}
  return false;
}
async function buildCoachPlan(e){
  e.preventDefault();
  const form=e.target, output=$('coach-result'), button=form.querySelector('button[type="submit"]');
  if(button.disabled)return false;
  button.disabled=true;
  output.textContent='Building your plan…';
  const f=new FormData(form);
  try {
    const result=await api.coachPlan({model:f.get('model'),task:f.get('task'),consent:f.get('consent')==='yes'});
    output.textContent=result.plan;
  } catch(error) { output.textContent=error.message; }
  finally { button.disabled=false; }
  return false;
}
function clearApplicationReview(){
  $('application-review')?.replaceChildren();
}
function prepareApplication(event){
  event.preventDefault();
  const form=event.currentTarget, output=$('application-review');
  output.replaceChildren();
  let draft;
  try{
    draft=applicationStudio.prepare({...Object.fromEntries(new FormData(form)),title:form.dataset.title,company:form.dataset.company});
  }catch(error){output.textContent=error.message;return false}
  const panel=document.createElement('div');
  panel.className='card';
  function line(tag,value){
    const node=document.createElement(tag);node.textContent=value;panel.append(node);return node;
  }
  const heading=line('h2','Review application');
  heading.tabIndex=-1;
  line('p',draft.matched.length+' of '+draft.required+' listed skills matched. This is not an eligibility check.');
  line('p','Matches: '+(draft.matched.join(', ')||'None'));
  line('p','Not in your skills list: '+(draft.missing.join(', ')||'None'));
  function preview(title,value){
    const label=line('label',title);
    const area=document.createElement('textarea');area.value=value;area.rows=9;area.readOnly=true;label.append(area);
  }
  preview('ATS-friendly résumé draft',draft.resume);
  preview('Unsent application message',draft.email);
  const download=line('button',sampleMode()?'Download sample DOCX':'Download résumé DOCX');
  download.className='btn';
  download.type='button';
  download.addEventListener('click',()=>{
    const url=URL.createObjectURL(applicationStudio.docx(draft.sections));
    const a=document.createElement('a');a.href=url;a.download='SkillSync-Resume.docx';a.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  });
  const url=sampleMode()?null:applicationStudio.postingURL(form.dataset.url);
  if(url){
    const label=line('label','');
    const ok=document.createElement('input');ok.type='checkbox';
    label.append(ok,document.createTextNode(' I reviewed my details and verified this is the employer’s application page.'));
    const open=line('a','Continue to '+new URL(url).hostname);
    open.style.display='none';open.className='btn ghost';open.target='_blank';open.rel='noopener noreferrer';
    ok.addEventListener('change',()=>{open.style.display=ok.checked?'':'none';if(ok.checked)open.href=url;else open.removeAttribute('href')});
    line('p','Submit on the employer’s site yourself. Opening it does not share or submit your draft.');
  }else if(!sampleMode()){line('p','Use a verified HTTPS posting link to continue.')}
  output.append(panel);heading.focus();
  return false;
}
/* ===== Router ===== */
const PUB=['','login','register'];
async function route(){const[p='',id]=location.hash.slice(2).split('/');
if(p==='social-complete'&&!demoMode){
  history.replaceState(null,'','/#/login');
  try{const r=await api.finishSocial();setToken(r.token);go('dashboard');}
  catch{await route();toast('Sign-in expired. Try again.');}
  return;
}
if(p==='social-error'){
  history.replaceState(null,'','/#/login');await route();toast('Could not sign in with that provider. Try again.');
  return;
}
if(!PUB.includes(p)&&!token){go('login');return}
if(token&&(p=='login'||p=='register')){go('dashboard');return}
try{if(token&&!PUB.includes(p))await api.me();
const pg=p||'landing',fn=pages[pg]||pages.dashboard,b=await fn(id);
$('root').innerHTML=PUB.includes(p)?pub(b):shell(pg in pages?p:'dashboard',b);scrollTo(0,0)}
catch(e){$('root').innerHTML=pub('<div class="card auth"><h1>Something went wrong</h1><p class="mu" style="margin:10px 0">'+escapeHtml(e.message)+'</p><a class="btn" href="#/">Back to start</a></div>')}}
async function boot(){
  try{demoMode=(await api.health()).mode==='demo'}
  catch(error){$('root').textContent=error.message;return}
  addEventListener('hashchange',route);route();
}
boot();
