"""Reject ambiguous research objects. Collect DOI-backed data from selected archives."""
import re,glob,gzip,json,sys
from pathlib import Path
from collections import Counter
HERE=Path(__file__).resolve().parent
STORE=HERE/'batches'
PUBLISHERS={'10.1594/pangaea.':'PANGAEA','10.1594/ieda/':'IEDA','10.5061/dryad.':'Dryad',
 '10.5517/cc':'Cambridge Crystallographic Data Centre','10.17632/':'Mendeley Data',
 '10.7910/dvn/':'Harvard Dataverse','10.6073/pasta/':'Environmental Data Initiative',
 '10.17188/':'Materials Project','10.3886/':'ICPSR','10.15468/':'GBIF',
 '10.5281/zenodo.':'Zenodo','10.6084/m9.figshare.':'Figshare','10.4232/':'GESIS'}
def archive(k,title):
    if '/' in k[14:] and k.startswith('10.7910/dvn/'):return ''
    if re.search(r'\.(?:gif|zip|txt|tsv|csv|r|sav|dta|pdf|docx?|ipynb|py|gz|jpe?g|png|xls[x]?|rds|md|rmd|mp4|xml|tab|pptx?)$|(?:^|\s)(?:supplementary (?:fig|material|file)|readme\b|slides\b|appendix\b|powerpoint\b|poster\b|\.pdf\b)',title,re.I):return ''
    for prefix,provider in PUBLISHERS.items():
        if k.startswith(prefix):
            if provider in ('Zenodo','Figshare') and not re.search(r'\b(?:data[ -]?sets?|data (?:from|for|underlying)|(?:raw|survey|observational|measurement|experimental|replication|weather|census) data|time series)\b',title,re.I):return ''
            if provider=='ICPSR' and re.search(r'\.ds\d+',k):return ''
            return provider
    return ''
def reduce_raw():
    counts=Counter();n=0;arr=[]
    for f in sorted(STORE.glob('research.*.gz')):
        for k,title,date,via in json.load(gzip.open(f))[3]:
            p=archive(k,title)
            if p:
                arr.append([k,title,date,p]);counts[p]+=1;n+=1
        if len(arr)>=10000 or f==sorted(STORE.glob('research.*.gz'))[-1]:
            with gzip.open(STORE/f'archive.{n:07d}.gz','wt',compresslevel=6) as out:
                json.dump(['archive','Global','2020-08-17',arr],out,ensure_ascii=False,separators=(',',':'))
            arr=[]
    print(n,counts)
if __name__=='__main__':reduce_raw()

