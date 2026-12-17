/* API client. Every call hits the FastAPI backend under /api. */
const API=(window.SKILLSYNC_API_BASE||'').replace(/\/+$/,'')+'/api',wait=(v,ms=150)=>new Promise(r=>setTimeout(()=>r(v),ms));
let token=null;try{token=localStorage.getItem('ss_token')}catch(e){}
const state={user:null,target:''};
function setToken(t){token=t;try{t?localStorage.setItem('ss_token',t):localStorage.removeItem('ss_token')}catch(e){}}
function logout(){setToken(null);state.user=null;go('')}
async function call(method,path,body,form){const h={};if(token)h.Authorization='Bearer '+token;let b;if(form)b=form;else if(body){h['Content-Type']='application/json';b=JSON.stringify(body)}
let r;try{r=await fetch(API+path,{method,headers:h,body:b})}catch(e){throw new Error('Cannot reach the server. Is the backend running?')}
if(r.status==401&&token){logout();throw new Error('Session expired. Please log in again.')}
if(!r.ok){let m='Request failed ('+r.status+')';try{const j=await r.json();m=typeof j.detail=='string'?j.detail:(j.detail||[]).map(d=>d.msg).join('; ')||m}catch(e){}const err=new Error(m);err.status=r.status;throw err}
return r.status===204?null:r.json()}
const api={
health:()=>call('GET','/health'),socialProviders:()=>call('GET','/auth/social/providers'),finishSocial:()=>call('POST','/auth/social/finish'),startDemo:()=>call('POST','/auth/demo'),
coachModels:()=>call('GET','/coach/models'),coachPlan:b=>call('POST','/coach/plan',b),
register:b=>call('POST','/auth/register',b),login:b=>call('POST','/auth/login',b),
me:()=>call('GET','/me').then(u=>(state.user=u,state.target=u.target,u)),saveMe:u=>call('PUT','/me',u),
skills:()=>call('GET','/skills'),evidence:()=>call('GET','/evidence'),addEvidence:f=>call('POST','/evidence',{type:f.ty,title:f.t}),
uploadResume:f=>{const fd=new FormData();fd.append('file',f);return call('POST','/resume',null,fd)},
roles:()=>call('GET','/roles'),setTarget:r=>call('PUT','/target',{role:r}),analysis:r=>call('GET','/analysis'+(r?'?role='+encodeURIComponent(r):'')),
challenges:()=>call('GET','/challenges'),challenge:id=>call('GET','/challenges/'+id),submit:(id,b)=>call('POST',`/challenges/${id}/submit`,b),
evaluation:id=>call('GET','/evaluations/'+(id||'latest')).catch(e=>{if(e.status==404)return null;throw e}),
jobs:()=>call('GET','/jobs'),auto:()=>call('GET','/auto-apply'),setAuto:p=>call('PUT','/auto-apply',p).then(r=>r.applied),
opportunities:()=>call('GET','/opportunities'),saveOpportunity:(id,b)=>call(id?'PUT':'POST','/opportunities'+(id?'/'+id:''),b),removeOpportunity:id=>call('DELETE','/opportunities/'+id),
apps:()=>call('GET','/applications'),apply:id=>call('POST','/applications',{job_id:id}),withdraw:id=>call('POST',`/applications/${id}/withdraw`)};
