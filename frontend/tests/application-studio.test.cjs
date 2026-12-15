const {test}=require('node:test');
const assert=require('node:assert/strict');
const studio=require('../js/application-studio.js');
const profile={name:'Asha & Co',contact:'asha@example.invalid',title:'Analyst Intern',company:'Example',
  skills:'Python; SQL; excel; SQL; C++',requirements:'sql, Tableau, python, C++',
  experience:'Edited a newsletter.\nBuilt a report with SQL and Python.\nBuilt a C++ tool.',
  education:'B.E. Computer Science'};

test('matches requirements without adding missing skills or invented facts',()=>{
  const result=studio.prepare(profile);
  assert.deepEqual(result.matched,['Python','SQL','C++']);
  assert.deepEqual(result.missing,['Tableau']);
  assert.equal(result.required,4);
  assert.ok(result.resume.indexOf('Built a report')<result.resume.indexOf('Edited a newsletter'));
  assert.ok(result.resume.indexOf('Built a C++ tool')<result.resume.indexOf('Edited a newsletter'));
  assert.doesNotMatch(result.resume+result.email,/Tableau/);
  assert.match(result.email,/^Subject: Application for Analyst Intern/);
  assert.throws(()=>studio.prepare({...profile,skills:' '}),/Enter your name/);
});
test('handoff accepts only credential-free HTTPS',()=>{
  for(const url of ['http://example.org','javascript:alert(0)','https://user@example.org','//example.org','bogus']){
    assert.equal(studio.postingURL(url),null);
  }
  assert.equal(studio.postingURL('https://careers.example.org/x'),'https://careers.example.org/x');
});
test('documents are packaged as single-column DOCX with escaped text',async()=>{
  const file=studio.docx(studio.prepare(profile).sections);
  assert.equal(file.type,'application/vnd.openxmlformats-officedocument.wordprocessingml.document');
  const bytes=Buffer.from(await file.arrayBuffer());
  assert.equal(bytes.readUInt32LE(0),0x04034b50);
  assert.match(bytes.toString(),/word\/document\.xml/);
  assert.match(bytes.toString(),/Asha &amp; Co/);
  assert.doesNotMatch(bytes.toString(),/<w:(?:tbl|drawing|cols)/);
});

test('sample page locks fictional inputs and private page displays the saved job safely', async ()=>{
  const vm=require('node:vm'), fs=require('node:fs');
  let sample=true, requests=0;
  const escapeHtml=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
  const context={sampleMode:()=>sample, escapeHtml,hd:(t,s)=>t+' '+s,api:{
    opportunities:async()=>{requests++;return [{id:42,title:'<unsafe>',company:'Real employer',posting_url:'https://example.org/career'}]},
    skills:async()=>[{n:'SQL',src:['Resume']},{n:'Unknown',src:[]}]
  }};
  const pages=vm.runInNewContext(fs.readFileSync(require.resolve('../js/pages.js'),'utf8')+'\n;pages',context);
  const fictional=await pages['apply-agent']();
  assert.match(fictional,/Asha Example/);
  assert.equal((fictional.match(/ readonly/g)||[]).length,6);
  assert.equal(requests,0);
  sample=false;
  const real=await pages['apply-agent']('42');
  assert.equal(requests,1);
  assert.match(real,/Real employer/);
  assert.match(real,/&lt;unsafe&gt;/);
  assert.doesNotMatch(real,/<unsafe>|Unknown|Asha Example/);
});
