from card_parts import *
import gzip
from collections import Counter
from urllib.parse import urlsplit,parse_qsl
p=catalog()
g=lambda k:json.loads(gzip.decompress(base64.b64decode(p[k])))
head=g('head')
rows=[r for i in range((len(head)+31)//32) for r in g('s'+str(i))]
approved=json.loads((here/'approved-routes.json').read_text())
keyless=[r for r in rows if r['access'].startswith('No key')]
def summary(rows):
 print('access',Counter(r['access'] for r in rows))
 for tag in ('family','source_key','review','route_role','method'):
  print(tag,Counter(r.get(tag,'') for r in rows))
 print('URL',Counter((r['access'],r.get('method'),bool(r.get('url')),bool(r.get('headers')),bool(r.get('op_count')))for r in rows).most_common(22))
if __name__=='__main__':
 print(Counter(h[4] for h in head));summary(keyless)
 for i in (414,415,662,1800,1935):
  r=rows[i];print(i,{k:str(v)[:130] for k,v in r.items() if k not in ('notes','licence','data','uses','sources','resources')})
