const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),vm=require('node:vm');
const studio=require('../js/application-studio.js');
const checked="2026-12-17T19:00:00+00:00";
const from=(file)=>fs.readFileSync(require.resolve('../js/'+file),'utf8');
const escapeHtml=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);

test('private job screen shows live-source controls, no sample application buttons',async()=>{
  const ctx={sampleMode:()=>false,hd:(t,s)=>t+' '+s};
  const pages=vm.runInNewContext(from('pages.js')+'\n;pages',ctx);
  const html=await pages.jobs();
  assert.match(html,/Live Job Recommendations/);
  assert.match(html,/Internships only/);
  assert.match(html,/linkedin\.com\/jobs\//);
  assert.doesNotMatch(html,/practice applying|auto-apply|sample openings/i);
});

test('recommendation rendering escapes feed data, validates links, and handles an outage',async()=>{
  const result={textContent:'',innerHTML:'',isConnected:true};
  const button={disabled:false};
  const form={querySelector:()=>button};
  const event={preventDefault:()=>{},currentTarget:form};
  const posted={title:'<test intern>',location:'Chennai',company:'<company>',source:'Greenhouse',
    workplace:'',target_title_match:true,posting_url:'https://company.example/job/1'};
  let feed={checked_at:checked,total:1,sources:[{company:'Test','status':'checked'}],
    jobs:[posted,{...posted,posting_url:'javascript:alert(1)'}]}, sent;
  const ctx={applicationStudio:studio,FormData:class{get(k){return k==='location'?'Chennai':null}},
    $:()=>result,escapeHtml,toast:()=>{},api:{
      liveJobs:async p=>(sent=p,feed),
      saveOpportunity:async(_id,p)=>{assert.equal(p.posting_url,posted.posting_url);assert.equal(p.stage,'Saved')},
    }};
  const handlers=vm.runInNewContext(from('app.js').replace(/^boot\(\);$/m,'')+
    '\n;({runLiveJobSearch,saveLiveJob})',ctx);
  await handlers.runLiveJobSearch(event);
  assert.equal(sent.location,'Chennai');
  assert.match(result.innerHTML,/&lt;test intern&gt;/);
  assert.match(result.innerHTML,/https:\/\/company.example\/job\/1/);
  assert.doesNotMatch(result.innerHTML,/javascript:|<test intern>/);
  assert.equal(button.disabled,false);
  await handlers.saveLiveJob({dataset:{title:posted.title,company:posted.company,url:posted.posting_url}});
  feed={checked_at:checked,total:0,sources:[{company:'Test',status:'unavailable'}],jobs:[]};
  await handlers.runLiveJobSearch(event);
  assert.match(result.innerHTML,/No cached or sample openings are shown/);
  assert.doesNotMatch(result.innerHTML,/View original posting/);
});
