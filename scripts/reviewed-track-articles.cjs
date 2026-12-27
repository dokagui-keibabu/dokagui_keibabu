'use strict';
// Merge editorially checked reference links into an OFFLINE review candidate.
// No article download, automatic republication, or changes to ratings.
const fs=require('node:fs'),path=require('node:path');
const {validFeed,referenceDate,selectArticles}=require('../track-reference.js');
function attachArticles(base,entries,now=new Date()){
  const out=JSON.parse(JSON.stringify(base));
  const meetings=validFeed(out,now);
  if(out.status!=='ready'||!Array.isArray(entries))throw Error('Verified meeting feed and article list required');
  let updated=Date.parse(out.updated_at);
  for(const e of entries){
    const m=meetings.find(x=>x.venue===e?.venue&&x.date===e?.meeting_date);
    if(!m||!['turf','dirt'].includes(e.surface))throw Error('Unverified meeting or surface');
    m.surfaces??={};
    const s=m.surfaces[e.surface]??={};
    const prev=referenceDate(meetings,m,s,now);
    const fields=['venue','surface','topic','view_type','viewpoint','observed_date','forecast_date','published_at','reviewed_at','publisher','title','summary','url'];
    const a=Object.fromEntries(fields.filter(k=>Object.hasOwn(e,k)).map(k=>[k,e[k]]));
    const r=selectArticles({...s,kind:e.surface,articles:[a]},a.topic,m,prev,now);
    if(r.length!==1)throw Error('Article not admissible for '+e.venue+'/'+e.meeting_date+'/'+e.topic);
    s.articles??=[];
    if(!Array.isArray(s.articles))throw Error('Invalid existing articles');
    // Preserve separate viewpoints and scope. Do not repeat the same editorial row.
    if(s.articles.some(x=>x.url===a.url&&x.topic===a.topic&&x.viewpoint===a.viewpoint&&x.view_type===a.view_type&&
      (x.observed_date||x.forecast_date)===(a.observed_date||a.forecast_date)))throw Error('Duplicate article viewpoint');
    s.articles.push(a);
    updated=Math.max(updated,Date.parse(a.reviewed_at));
  }
  out.updated_at=new Date(updated).toISOString();
  return out;
}
function run(){
  const [baseFile,articleFile,outFile]=process.argv.slice(2);
  if(!baseFile||!articleFile||!outFile)throw Error('Usage: node scripts/reviewed-track-articles.cjs INPUT.json ARTICLES.json OUTPUT.candidate.json');
  const actualDir=fs.realpathSync(path.dirname(path.resolve(outFile)));
  const target=path.join(actualDir,path.basename(outFile));
  const root=fs.realpathSync(path.join(__dirname,'..'));
  if(!target.endsWith('.candidate.json')||target.startsWith(root+path.sep)||fs.existsSync(target))throw Error('New .candidate.json outside website checkout required');
  const read=f=>JSON.parse(fs.readFileSync(f,'utf8'));
  const out=attachArticles(read(baseFile),read(articleFile));
  fs.writeFileSync(target,JSON.stringify(out,null,2)+'\n',{flag:'wx'});
}
if(require.main===module)run();
module.exports={attachArticles};
