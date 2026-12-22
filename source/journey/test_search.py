from card_parts import *
import subprocess,re
shell=(dest/'index.html').read_text()
ctl=(dest/'preview.js').read_text()
examples=re.findall(r'data-query="([^"]+)"',shell)
assert len(set(examples))==4
src=ctl[ctl.index('const physName'):ctl.index('let view,')]+ctl[ctl.index('const cardIndex='):ctl.index('// This inspection view')]+shell[shell.index('function bytes('):shell.index('let background;')]
src+="""
(async()=>{
const dataSearch=await engine(packed.engine,packed.datasets,1)
indexer=await engine(packed.engine,packed.services,0)
head=await unpack('head'); byID=new Map(head.map(([id],i)=>[id,i]));
for (const term of checks){
  const r=lookup(term)
  console.log(term,r.ids.length,dataSearch(r.query,r.flags).length,r.items.slice(0,2).map(({i,n})=>[n,cardIndex.api[head[i][0]][9]]))
  if(term==='INDa' && (r.correction!=='india' || !dataSearch(r.query,r.flags).length || lookup(term,false,true).correction)) process.exitCode=1;
  const expected={weather:'community-0',groundwater:'water-001',satellite:'sat-ornl'};
  if(!r.ids.length || (expected[term] && head[r.ids[0]][0]!==expected[term]))process.exitCode=1
}
})().catch(e=>{console.error(e);process.exit(1)})
"""
prefix='const packed = JSON.parse(require("node:fs").readFileSync(0,"utf8")); const checks='+js(examples+['weather','groundwater','satellite','INDa','weather no key','पानी','water table','groundwatre'])+';'
# The controller exceeds the shell argument limit, so pipe the checked code and data.
subprocess.run(['node','-'],input=('const packed='+packed_source().decode()+';'+prefix.split(';',1)[1]+src).encode(),check=True,stderr=subprocess.PIPE)
