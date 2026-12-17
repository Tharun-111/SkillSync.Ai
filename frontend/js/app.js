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
function suggestPostingRequirements(){
  const text=$('posting-requirements'),status=$('posting-requirements-status');
  const target=$('application-studio')?.elements.namedItem('requirements');
  if(!text||!status||!target||sampleMode())return;
  const suggested=gapLearning.suggestFromPosting(text.value);
  if(!suggested.length){status.textContent='No supported skill names found. Enter the requirements manually.';return}
  const existing=target.value.split(/[,\n]/).map(value=>value.trim().toLowerCase());
  const added=suggested.filter(skill=>!existing.includes(skill.toLowerCase()));
  if(added.length){
    target.value=[target.value.trim(),...added].filter(Boolean).join('\n');
    clearApplicationReview();
  }
  status.textContent='Skills found: '+suggested.join(', ')+'. Keep only those the employer actually requires.';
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
  if (!sampleMode()) panel.append(gapLearning.render(document,draft.missing));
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
if(!PUB.includes(p)&&!token){go('login');return}
if(token&&(p=='login'||p=='register')){go('dashboard');return}
try{if(token&&!PUB.includes(p))await api.me();
const pg=p||'landing',fn=pages[pg]||pages.dashboard,b=await fn(id);
$('root').innerHTML=PUB.includes(p)?pub(b):shell(pg in pages?p:'dashboard',b);scrollTo(0,0);
if(p==='jobs'&&!demoMode)$('live-job-search')?.requestSubmit();}
catch(e){$('root').innerHTML=pub('<div class="card auth"><h1>Something went wrong</h1><p class="mu" style="margin:10px 0">'+escapeHtml(e.message)+'</p><a class="btn" href="#/">Back to start</a></div>')}}
async function boot(){
  try{demoMode=(await api.health()).mode==='demo'}
  catch(error){$('root').textContent=error.message;return}
  addEventListener('hashchange',route);route();
}
boot();

async function runLiveJobSearch(event){
  event.preventDefault();
  const form=event.currentTarget,result=$('live-job-result'),btn=form.querySelector('button[type=submit]');
  const values=new FormData(form);
  btn.disabled=true;
  result.textContent='Checking employer job boards…';
  try {
    const feed=await api.liveJobs({
      q:values.get('q')||'', location:values.get('location')||'',
      internships_only:String(values.get('internships_only')==='true'),
      target_only:String(values.get('target_only')==='true')
    });
    if(!result.isConnected)return false;
    const ok=feed.sources.filter(s=>s.status==='checked'),failed=feed.sources.filter(s=>s.status!=='checked');
    const ts=escapeHtml(new Date(feed.checked_at).toLocaleString());
    const top=ok.length?`${feed.total} matching posting${feed.total===1?'':'s'} · Checked ${ts}. Refresh window: up to 2 minutes.`:
      'No employer sources could be checked. No cached or sample openings are shown.';
    const note=failed.length?`<p class="mu sm">Unavailable: ${failed.map(s=>escapeHtml(s.company)).join(', ')}.</p>`:'';
    const checked=ok.length?`<p class="mu sm">Checked: ${ok.map(s=>escapeHtml(s.company)).join(', ')}.</p>`:'';
    const cards=feed.jobs.map(j=>{
      const link=applicationStudio.postingURL(j.posting_url);
      if(!link)return '';
      return `<article class="card">
        <h2>${escapeHtml(j.title)}</h2>
        <p class="mu sm">${escapeHtml(j.company)} · ${escapeHtml(j.location||'Location not listed')}${j.workplace?' · '+escapeHtml(j.workplace):''}</p>
        <p class="mu sm">Employer board via ${escapeHtml(j.source)}${j.target_title_match?' · Title matches your target role':''}</p>
        <div class="row" style="margin-top:12px"><a class="btn ghost" href="${escapeHtml(link)}" target="_blank" rel="noopener noreferrer">View original posting</a>
        <button type="button" class="btn ghost" data-title="${escapeHtml(j.title)}" data-company="${escapeHtml(j.company)}" data-url="${escapeHtml(link)}" onclick="saveLiveJob(this)">Save to tracker</button></div>
      </article>`;
    }).join('');
    result.innerHTML=`<div class="card" style="margin-bottom:14px"><p>${top}</p>${checked}${note}
      ${ok.length?'<p class="mu sm">Check eligibility, deadlines and availability on the original posting.</p>':''}</div>`+
      (cards?`<div class="grid g2">${cards}</div>`:
       (ok.length?'<p class="mu">No matching openings on the checked boards. Try broader filters.</p>':''));
  } catch (_) {
    if(result.isConnected)result.textContent='Could not check live openings. No sample jobs are shown. Please try again.';
  } finally {
    btn.disabled=false;
  }
  return false;
}

async function saveLiveJob(button){
  button.disabled=true;
  try {
    const {title,company,url}=button.dataset;
    await api.saveOpportunity(null,{title,company,posting_url:url,stage:'Saved'});
    button.textContent='Saved to tracker';
    toast('Saved. No application was submitted.');
  } catch (error) {
    button.disabled=false;
    toast(error.status===409?'This opening is already in your tracker.':'Could not save this posting.');
  }
}
