const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const directory=path.join(__dirname,'../js');
const source=fs.readFileSync(path.join(directory,'ui.js'),'utf8');
function forms(providers){
  const code=source+'\n;[auth(false,providers),auth(true,providers)]';
  return vm.runInNewContext(code,{providers});
}
test('both email forms remain available and show only configured OAuth providers',()=>{
  for(const html of forms([])) {
    assert.match(html,/type="email"/);
    assert.match(html,/type="password"/);
    assert.doesNotMatch(html,/Continue with/);
  }
  for(const html of forms(['microsoft'])) {
    assert.match(html,/method="post" action="\/api\/auth\/social\/microsoft\/start"/);
    assert.match(html,/Continue with Microsoft/);
    assert.doesNotMatch(html,/Continue with Google/);
  }
  for(const html of forms(['google','microsoft','unknown'])) {
    assert.match(html,/Continue with Google/);
    assert.match(html,/Continue with Microsoft/);
    assert.doesNotMatch(html,/unknown/);
  }
});
