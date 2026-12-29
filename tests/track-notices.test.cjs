const {test}=require('node:test'),assert=require('node:assert/strict');
const {get,advice}=require('../track-notices.js');
test('official treatment statement is date and venue specific; possibility is not application',()=>{
 const current=get('nakayama','2027-01-04');
 assert.equal(current.records.length,1);assert.equal(current.records[0].kind,'possible');
 assert.match(current.records[0].title,/場合あり/);
 assert.equal(get('nakayama','2027-01-06').records.length,0);
 assert.equal(get('ooi','2027-01-04').records.length,0);
 const historic=get('ooi','2020-12-19').records[0];assert.equal(historic.kind,'applied');assert.equal(historic.published,'2020-12-22');
 assert.equal(get('ooi','2026-12-29').records.length,0);
 assert.equal(get('kyoto','2027-01-04'),null);
 assert.match(advice,/実測で判断/);
});
