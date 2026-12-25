"""Export an offline review ledger of the exact built interactive API catalog."""
import base64
import csv
import gzip
import json
import re
from collections import Counter
from card_parts import catalog, dest, here
from pack_evidence import BASE, DEGRADED, load_json, mode, inventory, ingest, compare


def csv_safe(v):
    if isinstance(v,str) and v.lstrip().startswith(('=', '+', '-', '@')):
        return "'"+v
    return v


def group(e, tailored):
    if tailored:return 'Reviewed detail'
    if e['status'] in DEGRADED:return 'Provider evidence missing'
    if e.get('functions'):return 'Register and service tables'
    if e['status']=='registry':return 'Public register'
    if e.get('observed'):return 'Protocol and provider sample'
    if e['status']=='protocol':return 'Shared protocol'
    if e['status']=='snapshot':return 'Saved or archived reference'
    if e.get('topics') and not e.get('concepts') and (mode(e)=='guide topics' or e.get('catalogInputs')):
        return 'Guide headings only'
    if e['status']=='spec':return 'Specification'
    return 'Guide or published example'


def main():
    out=dest.parent/'Common-Indices-Details-Review'
    out.mkdir(parents=True,exist_ok=True)
    rows=inventory()
    docs=ingest(rows)
    compare(rows,docs)
    profiles=load_json(here/'detail_profiles.json')
    guides=load_json(here/'pilot_guides.json')
    data=catalog()
    def block(name):return json.loads(gzip.decompress(base64.b64decode(data[name])))
    saved={v['service_id'] for name in data if re.fullmatch(r's\d+',name) for v in block(name) if v.get('example')}
    presets=load_json(dest/'requests.json')
    shell=(dest/'index.html').read_text()
    examples=json.JSONDecoder().raw_decode(shell.split(', examples=',1)[1])[0]
    saved.update(k for k,plans in presets.items() if plans and plans[0]['url'] in examples)
    from public_sources import read
    workbook={item['id']:item for item in read()}
    records=[]
    shards={}
    reasons=Counter()
    for r in rows:
        key=r['id']
        i=int(r['local_details'].rsplit('&id=',1)[1])
        if i//64 not in shards:shards[i//64]=block('ev'+str(i//64))
        e=shards[i//64][key]
        if docs[key]!=e:raise ValueError('Rebuild before reviewing '+key)
        guide=guides.get(key,{})
        profile=profiles.get(key,{})
        reviewed=bool(guide or profile)
        url=(profile.get('sources') or [[None,None]])[0][1] or guide.get('source') or e['url']
        basis=group(e,reviewed)
        if reviewed:preview='reviewed detail'
        elif key in saved and not e.get('sample'):preview='previously saved example'
        elif e.get('functions'):preview='field and function explorer'
        elif e.get('observed'):preview='saved format list' if e['protocol']=='oai-pmh' else 'saved catalog record'
        elif e.get('protocol'):preview='repository requests' if e['protocol']=='oai-pmh' else 'page planner'
        elif mode(e)=='guide topics' and e.get('concepts'):preview='guided use'
        else:preview=mode(e)
        if key in workbook and not reviewed:
            entry=workbook[key]
            preview=('saved fields' if entry.get('sample') else 'use cases')
        if basis=='Provider evidence missing':gap=e.get('reason') or e['status']
        elif basis=='Guide headings only':gap='Resolve matching operation and input/output fields'
        elif e.get('failure'):gap='Refresh provider sample · '+e['failure']
        elif not reviewed and e.get('catalogInputs'):gap='Confirm saved request inputs in provider documentation'
        else:gap=''
        check=e.get('check',{})
        if check.get('source')=='limited' and not gap:gap='Confirm the operation and fields in provider documentation'
        if check.get('source')=='path':gap='Confirm fields for the published path'
        if check.get('source') in ('retired','parked'):gap='Review retired service or outdated reference'
        if check.get('demo')=='withdrawn':gap='Find a supported replacement for the retired example'
        if basis=='Provider evidence missing':reasons[e['status']]+=1
        ops=e.get('operations',[])
        row=dict(id=key,index=i,title=profile.get('title') or guide.get('title') or r['title'],
            provider=profile.get('provider') or guide.get('provider') or e.get('provider') or r['provider'],
            region=r['region'],topic=r['topic'],basis=basis,preview=preview,
            local_url='http://localhost:8777/#view=s&id='+str(i),source=url,
            additional=e.get('extra',''),source_date=(profile.get('checked') or '') if reviewed else e.get('date',''),
            function_table_date=e.get('functionDate',''),catalog_documentation=r['documentation'],
            extraction=e['status'],purpose=profile.get('summary') or guide.get('outcome') or e.get('purpose') or r['summary'],
            tester=r['review'].split(' ·')[0],access=profile.get('access') or e.get('access') or r['access'],
            demo_check=check.get('demo',''),demo_check_date=check.get('date',''),
            extracted_routes=len(ops),named_functions=len(e.get('functions',[])),
            service_inputs=len(e.get('inputs',[])),service_outputs=len(e.get('outputs',[])),
            catalog_parameters=bool(e.get('catalogInputs')),follow_up=gap,notes=profile.get('note') or guide.get('caveat') or e.get('note',''))
        if key in workbook:
            item=workbook[key]
            n=item['providerNote']
            if n.get('contract')=='unconfirmed':
                row.update(basis='Unverified request template',follow_up='Confirm resource ID and fields with the provider')
            row.update(access=item['access'],source=item['url'],additional=n['source'] if n['source']!=item['url'] else item.get('extra',''),
                       notes=item.get('note',''),catalog_documentation=item['url'])
        records.append(row)
    assert len({r['id'] for r in records})==len(records)==sum(len(s) for s in shards.values())
    for name,group_rows in [('API-evidence',records),('API-gaps',[r for r in records if r['follow_up']])]:
        with (out/(name+'.csv')).open('w',newline='',encoding='utf-8-sig') as f:
            writer=csv.DictWriter(f,fieldnames=list(records[0]))
            writer.writeheader()
            writer.writerows({k:csv_safe(v) for k,v in row.items()} for row in group_rows)
    with gzip.open(out/'API-evidence.jsonl.gz','wt',encoding='utf8') as f:
        for r in records:
            item=workbook.get(r['id'],{})
            extra={k:item[k] for k in ('providerNote','specFields') if k in item}
            f.write(json.dumps({**r,**extra,'evidence':docs[r['id']]},ensure_ascii=False,separators=(',',':'))+'\n')
    keys="index title provider region basis preview purpose source follow_up id topic".split()
    subset=[[r[k] for k in keys] for r in records]
    encoded=json.dumps(subset,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    template=(BASE/'review.html').read_text()
    (out/'API-review.html').write_text(template.replace('@@ROWS@@',encoded))
    bases=Counter(r['basis'] for r in records)
    previews=Counter(r['preview'] for r in records)
    print(bases,previews,reasons,sep='\n')
    def table(counts):
        return '\n'.join('| '+label+' | '+format(n,',')+' |' for label,n in counts.most_common())
    report=f"""# Common Indices · API first impressions

Open the [India and Nordic workbook review](public-sources.html) for row-level evidence and browser checks. Use the [interactive review](API-review.html) to filter by evidence and open any local first impression. The local review covers **{len(records):,} searchable API listings**, including restricted access references. Archived redirects and datasets are excluded. Each ID has exactly one row in [the ledger](API-evidence.csv). The [follow-up queue](API-gaps.csv) separates retrieval failures from heading-only material, saved request parameters and missing provider samples. [Structured extracts](API-evidence.jsonl.gz) contain the same rows with the underlying evidence for automated inspection.

## Try the local build

- [District rainfall](http://localhost:8777/#view=s&id=1867) compares the two historical values and the reported percentage difference.
- [Ulsan bus information](http://localhost:8777/#view=s&id=4663) has named public functions. Select a function to see its documented inputs.
- [Korean hospitals and pharmacies](http://localhost:8777/#view=s&id=4662) lets you select fields by purpose or search the original labels.
- [Razorpay IFSC](http://localhost:8777/#view=s&id=2961) connects a code and an example branch.
- [University of Zagreb](http://localhost:8777/#view=s&id=11323) compares metadata formats with a request for repository details.
- [Harvard Art Museums](http://localhost:8777/#view=s&id=1966) lets you choose artwork label fields.
- [Archived ration-card specification](http://localhost:8777/#view=s&id=12508) shows request field names. It takes no personal data.

## Strongest evidence shown

| Evidence | APIs |
| --- | ---: |
{table(bases)}

These are mutually exclusive groups. The existing reviewed experiences take precedence. A government register can describe thousands of distinct services in one file. It cannot establish that each service is working. The Korean register supplied individual fields for 6,592 services. Of those, {bases['Register and service tables']:,} also have named functions taken from individual pages. The 1,181 repository and catalog listings share protocol definitions. {bases['Protocol and provider sample']:,} yielded a fresh metadata excerpt. The remainder rely on the standard and the previously listed address. Additional services also use shared standards.

For {bases['Provider evidence missing']:,} listings the extraction yielded no usable provider evidence. {reasons['blocked']:,} were restricted or had uncertain crawl permission, {reasons['unavailable']:,} were unavailable, and {reasons['catalog']:,} supplied no suitable structure. Some still have catalog-level field names or a saved request. {bases['Guide headings only']:,} further records have headings without sufficient details to establish an operation. None of these counts represents live API success.

## Initial interaction

| First impression | APIs |
| --- | ---: |
{table(previews)}

A local field selection, request plan or project comparison is descriptive JSON. It does not certify an API response. Dates describe a snapshot or published record. Blank dates are unknown. The access column describes the listing. Test eligibility continues to come from the tester. No new execution privileges are assigned here.

## Review priorities

1. Check the follow-up queue for blocked or unavailable sources and replace stale links with canonical provider references. Respect access restrictions.
2. Review headings and automatically extracted paths against the correct product and version. Keep sample dates, source labels and archive warnings visible.
3. Confirm actual operations, parameters and responses before enabling additional live presets. Review the provider’s conditions for each use.

The service-level input and output counts exclude fields attached to individual operations. The extraction column describes the automated pass even when an existing reviewed detail has stronger evidence. The structured extracts omit complete provider documents and credentials.
"""
    (out/'API-evidence.md').write_text(report,encoding='utf-8')


if __name__=='__main__':
    main()
