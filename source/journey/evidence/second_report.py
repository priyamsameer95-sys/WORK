"""Export a row-level report tied to the built catalog and saved trial receipts."""
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[4] / 'work' / 'second'


def mapping(name):
    return json.loads((WORK / name).read_text(encoding='utf-8'))


def main():
    out = HERE.parents[3] / 'Common-Indices-Details-Review'
    with (WORK / 'baseline.csv').open(encoding='utf-8-sig', newline='') as file:
        before = {record['id']: record for record in csv.DictReader(file)}
    with (out / 'API-evidence.csv').open(encoding='utf-8-sig', newline='') as file:
        built = {record['id']: record for record in csv.DictReader(file)}
    batch = json.loads((HERE / 'second.json').read_text())
    sources = mapping('combined-status.json')
    trials = mapping('receipts.json')
    preflight = {}
    for folder in ('', 'more/', 'last/', 'further/'):
        preflight.update(mapping(folder + 'preflight.json'))
    local = mapping('local.json')
    new_direct = mapping('active.json')
    new_local = {key for key, trial in local.items() if trial['result'] == 'Local read passed'}
    checks = batch['checks']
    assert before.keys() == sources.keys() == checks.keys() <= built.keys()
    assert all(checks[key]['demo'] == 'passed' and key in trials for key in new_direct)
    assert all(checks[key]['demo'] == 'server' for key in new_local)

    rows = []
    for key, old in before.items():
        result = built[key]
        check = checks[key]
        source = sources[key]
        proof = batch['proof'].get(key)
        gap = result['follow_up']
        state = ('Evidence confirmed' if not gap else
                 'Reference updated, follow-up needed' if proof else 'Follow-up needed')
        url = 'http://localhost:8777/#view=s&id=' + result['index']
        local_url = url.replace(':8777', ':8791') if check['demo'] == 'server' else ''
        new_demo = 'Direct browser' if key in new_direct else 'Local tester' if key in new_local else ''
        browser_read = trials.get(key, {})
        is_verified_ref = proof and check['source'] not in ('parked', 'retired')
        reviewed_url = proof['url'] if is_verified_ref else ''
        if check['source'] == 'retired' and proof:
            reviewed_url = proof['url']
        rows.append({
            'id': key,
            'title': result['title'],
            'provider': result['provider'],
            'documentation_result': state,
            'previous_gap': old['follow_up'],
            'remaining_gap': gap,
            'evidence': check['source'],
            'source_check': source['result'],
            'reviewed_reference': reviewed_url,
            'source_checked': source.get('url', '') if check['source'] not in ('parked', 'retired') else reviewed_url,
            'source_digest': source.get('sha256') or source.get('sha') or '',
            'source_notes': source.get('notes', ''),
            'request_preview': check['demo'],
            'new_demo': new_demo,
            'trial_preflight': preflight.get(key, {}).get('result', ''),
            'browser_check': browser_read.get('result', ''),
            'browser_check_date': browser_read.get('date', ''),
            'tested_request': browser_read.get('url', ''),
            'response_fields': ', '.join(check.get('fields', [])),
            'request_notes': check.get('note', ''),
            'listing': url,
            'local_tester': local_url,
        })
    rows.sort(key=lambda row: (not row['new_demo'], bool(row['remaining_gap']), row['title'].casefold(), row['id']))
    with (out / 'Second-pass.csv').open('w', encoding='utf-8-sig', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys())
        writer.writeheader()
        for row in rows:
            writer.writerow({key: "'" + value if value.lstrip().startswith(('=', '+', '-', '@')) else value
                             for key, value in row.items()})

    closed = sum(not row['remaining_gap'] for row in rows)
    remaining = len(rows) - closed
    passed = sum(trial['result'] == 'Passed' for trial in trials.values())
    summary = (f'{closed:,} documentation gaps closed and {remaining:,} still open. '
               f'{len(batch["proof"]):,} listings received updated references, descriptions or access details.')
    demo_summary = (f'{len(new_direct)} new demos ran directly in the browser and {len(new_local)} more ran '
                    f'through the localhost tester. {passed} of {len(trials)} direct browser checks returned usable data.')
    keys = ('id', 'title', 'provider', 'evidence', 'remaining_gap', 'request_preview',
            'listing', 'reviewed_reference', 'local_tester', 'source_notes', 'new_demo')
    data = json.dumps([[row[key] for key in keys] for row in rows], ensure_ascii=False, separators=(',', ':'))
    data = data.replace('<', r'\u003c')
    template = (HERE / 'followup.html').read_text()
    changes = {
        ' · Listing review': ' · Documentation and demo review',
        'Local review · 23 Dec 2026': 'Local catalog review',
        '<a href="Follow-up.csv">Listing CSV</a><a href="Source-checks.csv">Source checks</a>':
            '<a href="Second-pass.csv">Download listing report</a>',
        '2,063 listings reviewed': f'{len(rows):,} listings reviewed',
        '336 documentation gaps closed. 1,727 remain open. A local preview can work even when the provider cannot be reached. Browser results describe a single check of the default request.':
            summary + '</p><p>' + demo_summary,
        '8777|8796': '8777|8791',
        "server:'Server only'": "server:'Local tester only'",
        "parked:'Old domain parked'": "parked:'Outdated provider link'",
        "server,note] of hits": "server,note,newDemo] of hits",
        "top.append(titleBox,node('strong',text[status]));":
            "top.append(titleBox,node('strong',newDemo?'New demo · '+newDemo:text[status]));",
        "' listings · '+hits.filter(": "(hits.length===1?' listing · ':' listings · ')+hits.filter(",
        "'Try local server'": "'Open localhost tester'",
        '@@DATA@@': data,
    }
    for old, new in changes.items():
        assert template.count(old) == 1, old
        template = template.replace(old, new)
    (out / 'Second-pass.html').write_text(template, encoding='utf-8')
    print(summary)
    print(demo_summary)


if __name__ == '__main__':
    main()
