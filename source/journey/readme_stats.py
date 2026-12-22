"""One editorial guide. Regenerate the frozen example responses explicitly, never during a build."""
import datetime, json, time
from pathlib import Path
from urllib.parse import urlencode
from request_rules import prepare_plan

HERE = Path(__file__).resolve().parent
GUIDE = json.loads((HERE/'readme_stats.json').read_text())
SAMPLES = HERE/'readme_stats_samples.json'
ID = GUIDE['id']

def requests_for(r):
    if (r.get('service_id') != ID or r.get('access') != 'No key' or
            r.get('docs_url') != GUIDE['repository'] or r.get('family') != 'community'):
        raise ValueError('Review the GitHub Readme Stats identity and access before publishing')
    return requests()

def requests():
    fields = {
        'username':dict(key='username',label='GitHub username',type='slug'),
        'repo':dict(key='repo',label='Repository',type='identifier'),
        'layout':dict(key='layout',label='Layout',type='enum',values=['compact','donut','pie']),
        'show_icons':dict(key='show_icons',label='Show icons',type='enum',values=['true','false']),
        'theme':dict(key='theme',label='Theme',type='enum',values=['dark','radical','tokyonight'],optional=True),
    }
    return [dict(url=GUIDE['homepage']+c['path']+'?'+urlencode(c['query']),label=c['name'],
                 fields=[fields[key] for key in [*c['query'],'theme']],format='svg',
                 evidence=GUIDE['repository']+'#'+c['anchor']) for c in GUIDE['cases']]

def load_guide(plans):
    frozen=json.loads(SAMPLES.read_text())
    if [p['url'] for p in plans[ID]] != list(frozen['cards']):
        raise ValueError('Refresh sample responses after changing guide request order or defaults')
    return dict(GUIDE,examples=frozen)

if __name__=='__main__':
    from serve import preview
    cards={}
    for p in requests():
        url=p['url']
        result=preview(url,prepare_plan(p))
        cards[url]=result['data']
        print(result['http'],p['label'],len(result['data']))
        time.sleep(1.1)
    temp=SAMPLES.with_suffix('.part')
    temp.write_text(json.dumps(dict(date=datetime.date.today().isoformat(),cards=cards),indent=2)+'\n')
    temp.replace(SAMPLES)
