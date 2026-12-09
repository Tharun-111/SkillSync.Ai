const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const read = file => fs.readFileSync(path.join(__dirname, '..', 'js', file), 'utf8');

test('the tracker renders real postings without injecting untrusted titles or links into markup', async () => {
  const item = {
    id: 8, title: '<Lead> "Engineer"', company: 'Trial & Co',
    posting_url: 'https://example.org/post?a=1&b=2', stage: 'Interviewing',
  };
  const context = vm.createContext({api: {opportunities: async () => [item]}});
  vm.runInContext(read('ui.js') + '\n' + read('pages.js'), context);
  const list = await vm.runInContext('pages.tracker()', context);
  assert.match(list, /Employers are not contacted/);
  assert.match(list, /&lt;Lead&gt; &quot;Engineer&quot;/);
  assert.match(list, /Trial &amp; Co/);
  assert.match(list, /href="https:\/\/example\.org\/post\?a=1&amp;b=2"/);
  assert.match(list, /target="_blank" rel="noopener noreferrer"/);
  assert.match(list, /href="#\/tracker\/8"/);
  assert.doesNotMatch(list, /<Lead>/);
  const edit = await vm.runInContext('pages.tracker("8")', context);
  assert.match(edit, /data-record-id="8"/);
  assert.match(edit, /<option selected>Interviewing<\/option>/);
  const missing = await vm.runInContext('pages.tracker("9")', context);
  assert.match(missing, /not in your tracker/);
});

test('the tracker API client handles the empty delete response', async () => {
  const calls = [];
  const context = vm.createContext({
    window: {}, localStorage: {getItem: () => 'test-session'},
    fetch: async (url, options) => {
      calls.push([url, options.method, options.headers.Authorization]);
      return {status: 204, ok: true, json() { throw Error('empty response'); }};
    },
  });
  vm.runInContext(read('api.js'), context);
  const result = await vm.runInContext('api.removeOpportunity(8)', context);
  assert.equal(result, null);
  assert.deepEqual(calls, [['/api/opportunities/8', 'DELETE', 'Bearer test-session']]);
});
