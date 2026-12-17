(() => {
  'use strict';
  const el=id=>document.getElementById(id);
  const add=(parent,tag,text,cls)=>{
    const item=document.createElement(tag);item.textContent=text??'';
    if(cls)item.className=cls;
    parent.append(item);return item;
  };
  const samples={
    data:{title:'Data Analyst Intern',requirements:'Python, SQL, Machine Learning',skills:'Python, Git',
      experience:'Cleaned fictional sales data with Python and published a reproducible analysis in Git.'},
    backend:{title:'Backend Developer Intern',requirements:'Python, Git, FastAPI, Docker',skills:'Python, Git',
      experience:'Built tested Python utilities for a fictional inventory project.'},
    frontend:{title:'Frontend Developer Intern',requirements:'React, Git, Docker',skills:'Git',
      experience:'Used Git to review accessibility improvements for a fictional site.'}
  };
  let sample;
  function renderSample(){
    sample=applicationStudio.prepare({name:'Asha Example',company:'Fictional Studio',...samples[el('sample-role').value]});
    const summary=el('sample-summary');
    summary.replaceChildren();
    add(summary,'p','Sample candidate: Asha Example');
    add(summary,'p','Confirmed matches: '+(sample.matched.join(', ')||'None'));
    add(summary,'p','Skills to work on: '+(sample.missing.join(', ')||'None'));
    el('sample-roadmap').replaceChildren(gapLearning.render(document,sample.missing));
    el('sample-resume').textContent=sample.resume;
  }
  el('sample-role').addEventListener('change',renderSample);
  el('sample-download').addEventListener('click',()=>{
    const href=URL.createObjectURL(applicationStudio.docx(sample.sections));
    const link=document.createElement('a');
    link.href=href;link.download='SkillSync-Fictional-Sample.docx';link.click();
    setTimeout(()=>URL.revokeObjectURL(href),1000);
  });
  renderSample();

  el('job-search').addEventListener('submit',async event=>{
    event.preventDefault();
    const form=event.currentTarget,button=form.querySelector('button');
    const fields=new FormData(form),params=new URLSearchParams({
      q:String(fields.get('q')||''),
      location:String(fields.get('location')||''),
      internships_only:String(fields.has('internships_only'))
    });
    const results=el('job-results'),status=el('job-status');
    results.replaceChildren();status.textContent='Checking employer boards…';button.disabled=true;
    try{
      const resp=await fetch('/api/jobs/recommendations?'+params,{signal:AbortSignal.timeout(20000)});
      if(!resp.ok)throw new Error('Could not check the boards');
      const data=await resp.json();
      const checked=data.sources.filter(s=>s.status==='checked'),unavailable=data.sources.filter(s=>s.status!=='checked');
      const count=data.total;
      const stamp=data.checked_at?new Date(data.checked_at).toLocaleString():'';
      status.textContent=checked.length?(count?(data.jobs.length===count?count+' current openings':'Showing '+data.jobs.length+' of '+count+' current openings'):'No current openings matched these filters.'):'No employer boards could be checked right now.';
      if(stamp)status.textContent+=' Checked '+stamp+'.';
      if(unavailable.length)status.textContent+=' Unavailable: '+unavailable.map(s=>s.company).join(', ')+'.';
      for(const j of data.jobs){
        const url=applicationStudio.postingURL(j.posting_url);
        if(!url)continue;
        const card=add(results,'article','', 'card');
        add(card,'h3',j.title);
        add(card,'p',[j.company,j.location,j.workplace].filter(Boolean).join(' · '),'mu sm');
        const link=add(card,'a','Open employer posting','btn ghost');
        link.href=url;link.target='_blank';link.rel='noopener noreferrer';
      }
    }catch{
      status.textContent='Could not check the employer boards right now. Please try again.';
    }finally{button.disabled=false}
  });
})();
