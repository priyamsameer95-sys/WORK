"""Read the cached documents as inert text. Retain matching excerpts privately for human review."""
from second_search import *
def normalize(t):
    return flat(re.sub(r'[\x00-\x1f`]', ' ',t))
def mine():
    init()
    ls=all_links()
    texts={}
    for k,r in group().items():
        texts[k]={}
        if hold(r):continue
        for u in ls[k]:
            if f.get_status(u).get('result')!='fetched':continue
            m=f.get_status(u)
            if m['url'] in texts[k]:continue
            p=read_page(u)
            if p['kind'] not in ('HTML','Text','OpenAPI'):continue
            data=gzip.decompress(f.file_for(u,'gz').read_bytes())
            t=parse(data,m['mime'],m['url'])
            texts[k][m['url']]=dict(sha256=m['sha256'],title=p['heading'],text=normalize(t['text'])[:290000],candidate=p.get('proof'))
        gh=mapping('github/'+k[10:]+'.json')
        if gh:texts[k][gh['url']]=dict(sha=gh['sha'],text=normalize(gh['markdown']),title='README')
    write(S/'pages.json',texts)
    print('Raw document sets',sum(bool(v)for v in texts.values()))
    print('Fields',sum(any(d.get('candidate')for d in us.values())for us in texts.values()))
if __name__=='__main__':mine()
