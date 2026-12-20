const {test}=require('node:test');
const assert=require('node:assert/strict');
const app=require('../js/application-studio.js');
const learning=require('../js/gap-learning.js');

const prepare=(requirements,skills)=>app.prepare({
  title:'Data Intern', company:'Fictional Co', name:'Example User', requirements, skills
});

test('confirmed equivalents do not create duplicate or false gaps',()=>{
  const draft=prepare('Docker; SQL; React.js; Structured Query Language; Python','ReactJS; Python 3');
  assert.equal(draft.required,4);
  assert.deepEqual(draft.matched,['ReactJS','Python 3']);
  assert.deepEqual(draft.missing,['Docker','SQL']);
  assert.deepEqual(learning.roadmap(draft.missing).known.map(t=>t.skill),['SQL','Docker']);
  assert.doesNotMatch(draft.resume,/Docker|SQL/);
});
test('no employer inference and no speculative resources',()=>{
  const draft=prepare('Pandas; Java; Fast API; Internal employer system','Python');
  const {known,unsupported}=learning.roadmap(draft.missing);
  assert.deepEqual(known.map(t=>t.skill),['FastAPI']);
  assert.deepEqual(unsupported,['Pandas','Java','Internal employer system']);
  assert.ok(known.every(t=>new URL(t.url).protocol==='https:'));
  assert.equal(learning.roadmap(prepare('SQL','SQL').missing).known.length,0);
});
function dom(){
  class Node {
    constructor(tag){this.tag=tag;this.children=[];this.events={};this.value='';this.textContent='';}
    append(child){child.parentNode=this;this.children.push(child)}
    set textContent(v){this.text=v;this.children=[]}
    get textContent(){return this.text+this.children.map(c=>c.textContent).join(' ')}
    setAttribute(k,v){this[k]=v}
    addEventListener(k,v){this.events[k]=v}
    find(fn){return (fn(this)?[this]:[]).concat(...this.children.map(x=>x.find(fn)))}
  }
  return {createElement:tag=>new Node(tag),createTextNode:text=>{const x=new Node('#text');x.textContent=text;return x}};
}
test('practice check grades and clears edits without modifying the draft',()=>{
  const draft=prepare('SQL','Python');
  const section=learning.render(dom(),draft.missing);
  const [first,second]=section.find(x=>x.tag==='select');
  const [grade]=section.find(x=>x.tag==='button');
  const [status]=section.find(x=>x.role==='status');
  assert.match(section.textContent,/not employer exams or certifications/);
  grade.events.click();assert.match(status.textContent,/Answer every question/);
  first.value='0'; second.value='0'; grade.events.click();assert.equal(status.textContent,'1 / 2 correct.');
  second.value='1';second.events.change();assert.equal(status.textContent,'');
  grade.events.click();assert.equal(status.textContent,'2 / 2 correct.');
  assert.deepEqual(draft.missing,['SQL']);
  assert.doesNotMatch(draft.resume,/SQL/);
});

test('job description suggestions only report named catalog skills and do not infer nearby tools',()=>{
  const helper=require('../js/gap-learning.js');
  assert.deepEqual(helper.suggestFromPosting('Required: Python 3, React.js, and SQL. Docker containers preferred.'),
    ['Python','SQL','React','Docker']);
  assert.deepEqual(helper.suggestFromPosting('HTML, GitHub, NoSQL, spreadsheet reporting, deployment'),[]);
  assert.deepEqual(helper.suggestFromPosting('fast api, Git, scikit-learn'), ['Git','FastAPI','Machine Learning']);
});

test('only a missing SQL skill offers optional external graded practice',()=>{
  const links=missing=>learning.render(dom(),missing).find(x=>x.tag==='a');
  const external=links(['SQL','Python']).find(x=>x.href==='https://cs50.harvard.edu/sql/psets/1/');
  assert.ok(external);
  assert.equal(external.target,'_blank');
  assert.equal(external.rel,'noopener noreferrer');
  assert.ok(links(['SQL']).some(x=>x.href==='https://www.postgresql.org/docs/current/tutorial-sql.html'));
  assert.ok(!links(['Python','Docker']).some(x=>x.href===external.href));
  assert.ok(!links(prepare('SQL','SQL').missing).some(x=>x.href===external.href));
});
