"""Generate an offline Day 1 release candidate and its private decision log.

Usage and release gates are in docs/indexation.md. Never run against a serving
folder. No raw GSC records, scores or private paths are returned by the public API.
"""
import argparse
import csv
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from index_audit import BASE, begin, checkpoint, digest, read_clicks, setup
from index_policy import POLICY_VERSION
from index_sitemaps import SITE, generate_sitemaps
from index_static import stage_static


def count(db, query, params=()):
    return db.execute(query, params).fetchone()[0]


def classify(db, clicks, core):
    """Recompute protected groups after every import, including overlaps."""
    if not checkpoint(db, 'complete') or checkpoint(db,'complete') != checkpoint(db,'signature'):
        raise ValueError('No completed snapshot')
    db.executescript("""
        DROP TABLE IF EXISTS temp.traffic;
        DROP TABLE IF EXISTS temp.groups_review;
        DROP TABLE IF EXISTS temp.core;
        DROP TABLE IF EXISTS temp.plan;
        CREATE TEMP TABLE traffic(url TEXT PRIMARY KEY, clicks INTEGER NOT NULL) WITHOUT ROWID;
        CREATE TEMP TABLE core(url TEXT PRIMARY KEY) WITHOUT ROWID;
    """)
    # Fold existing record redirects into their single stable owner. Unproven
    # aliases stay unresolved and explicitly block release.
    owners = {}
    for url, value in clicks.items():
        if url.startswith(SITE + '/record/'):
            parts = url.removeprefix(SITE + '/record/').removesuffix('/').split('/')
            if len(parts) == 2:
                entry = db.execute('SELECT url FROM records WHERE kind=? AND id=?', parts).fetchone()
                if entry:
                    url = entry[0]
        owners[url] = max(owners.get(url, 0), value)
    with db:
        db.executemany('INSERT INTO traffic VALUES(?,?)', owners.items())
        db.executemany('INSERT INTO core VALUES(?)', ((url,) for url in core))
        if count(db, """SELECT count(*) FROM core LEFT JOIN inventory USING(url)
                 WHERE child IS NULL OR child NOT LIKE 'sitemap-pages-%'"""):
            raise ValueError('Unlisted or noneditorial URL in core input')
        missing = count(db, 'SELECT count(*) FROM records LEFT JOIN inventory USING(url) WHERE child IS NULL')
        extra = count(db, """SELECT count(*) FROM inventory LEFT JOIN records USING(url)
            WHERE id IS NULL AND child NOT LIKE 'sitemap-pages-%'""")
        if missing or extra:
            raise ValueError(f'Baseline feed and sitemap mismatch: {missing} missing, {extra} extra')
    # Equivalent candidates are suggestions only. A human must verify ownership
    # before promoting a canonical change. Edition differences stay independent.
    db.executescript("""
        CREATE TEMP TABLE groups_review AS
        SELECT candidate_key, count(*) n, count(distinct resource_key) editions,
               count(*) - count(distinct resource_key) repeated
          FROM records WHERE candidate_key IS NOT NULL
          GROUP BY candidate_key HAVING count(*) > 1;
        CREATE UNIQUE INDEX temp.group_key ON groups_review(candidate_key);
        CREATE TEMP TABLE plan AS
        SELECT r.kind, r.id, r.url, r.score, r.tier, r.reasons, r.featured, r.flags,
               r.eligible, r.verified_api, r.candidate_key, t.clicks, i.lastmod,
               CASE
                 WHEN g.repeated>0 THEN 'review_duplicate'
                 WHEN r.tier=2 AND r.eligible=0 THEN 'review_minimums'
                 WHEN r.tier=2 AND (r.featured OR r.kind='dataset') THEN 'featured'
                 WHEN r.tier=2 AND r.verified_api THEN 'apis-verified'
                 WHEN r.tier=2 THEN 'review_api'
                 WHEN t.clicks>0 THEN 'protected'
                 ELSE 'stub_preview'
               END AS disposition
          FROM records r JOIN inventory i USING(url)
          LEFT JOIN traffic t USING(url)
          LEFT JOIN groups_review g USING(candidate_key);
        CREATE UNIQUE INDEX temp.plan_url ON plan(url);
    """)
    if count(db, """SELECT count(*) FROM plan WHERE disposition='stub_preview'
                    AND (featured OR clicks>0 OR tier<>3)"""):
        raise ValueError('Unexpected protected demotion')
    if count(db,'SELECT count(*) FROM plan') != count(db, 'SELECT count(*) FROM records'):
        raise ValueError('Incomplete decision set')


def save_csv(target, cursor):
    with target.open('x', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow([col[0] for col in cursor.description])
        writer.writerows(cursor)


def export_runtime(db, target):
    """Export a separate, release-bound database with no traffic or source evidence."""
    if target.exists():
        raise ValueError('Use an empty preview runtime')
    db.execute('ATTACH DATABASE ? AS runtime', (str(target),))
    try:
        with db:
            db.execute('CREATE TABLE runtime.meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)')
            db.executemany('INSERT INTO runtime.meta VALUES(?,?)', (
                ('schema_version', '1'), ('catalog_sha256', checkpoint(db, 'catalog_sha256')),
                ('policy_version', POLICY_VERSION)))
            db.execute("""CREATE TABLE runtime.decisions(
                kind TEXT, id TEXT, canonical_url TEXT NOT NULL, action TEXT NOT NULL,
                PRIMARY KEY(kind,id)) WITHOUT ROWID""")
            db.execute("""INSERT INTO runtime.decisions
                SELECT kind,id,url, CASE WHEN disposition='stub_preview' THEN 'noindex'
                   WHEN disposition IN ('featured','apis-verified') THEN 'index'
                   ELSE 'keep' END FROM plan ORDER BY kind,id""")
            if count(db,'SELECT count(*) FROM runtime.decisions') != count(db,'SELECT count(*) FROM records'):
                raise ValueError('Runtime coverage mismatch')
    finally:
        db.execute('DETACH DATABASE runtime')


def summary(db):
    def number(q):
        return count(db, 'SELECT count(*) FROM '+q)
    return {
        'mode':'offline_review_only', 'production_ready':False, 'policy':POLICY_VERSION,
        'catalog_sha256':checkpoint(db,'catalog_sha256'), 'as_of':checkpoint(db,'as_of'),
        'record_count':number('plan'), 'raw_tier_2':number('plan WHERE tier=2'),
        'raw_tier_3':number('plan WHERE tier=3'), 'featured':number('plan WHERE featured=1'),
        'eligible':number('plan WHERE eligible=1'), 'core':number('core'),
        'existing_sitemap_urls': number('inventory'),
        'existing_with_date':number('inventory WHERE lastmod IS NOT NULL'),
        'traffic_urls':number('traffic WHERE clicks>0'),
        'clicked_records':number('plan WHERE clicks>0'),
        'clicked_tier_3':number('plan WHERE clicks>0 AND tier=3'),
        'unmapped_clicks':number('traffic LEFT JOIN inventory USING(url) WHERE clicks>0 AND child IS NULL'),
        'unobserved_records':number('plan WHERE clicks IS NULL'),
        'raw_tier_2_missing_url':number('plan WHERE tier=2 AND (flags & 16)=0'),
        'proposed':dict(db.execute('SELECT disposition,count(*) FROM plan GROUP BY disposition')),
        'unresolved_identity_groups':number('groups_review WHERE repeated>0'),
        'distinct_edition_groups':number('groups_review WHERE editions>1'),
        'gates':['Offline outputs cannot activate production.',
                 'Resolve incomplete traffic coverage and all held records before promotion.',
                 'Recheck authoritative property, release parity, public HTTP and rollback evidence.']
    }


def export(db, out, static_root=None):
    out = Path(out)
    if out.exists():
        raise ValueError('Refusing to overwrite an earlier preview')
    with TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp)/'candidate'
        stage.mkdir()
        save_csv(stage/'tiers.csv', db.execute("""SELECT kind,tier,score,featured,eligible,disposition,
            count(*) AS records FROM plan GROUP BY 1,2,3,4,5,6 ORDER BY 1,2,3,4,5,6"""))
        save_csv(stage/'url_changes.csv', db.execute("""SELECT kind,id,url,score,tier,flags,reasons,
            featured,eligible,clicks,disposition,lastmod FROM plan ORDER BY url"""))
        save_csv(stage/'review_queue.csv', db.execute("""SELECT kind,id,url,score,tier,featured,clicks,
            disposition,reasons,lastmod FROM plan WHERE disposition LIKE 'review_%' OR clicks>0
            ORDER BY coalesce(clicks,0) DESC,featured DESC,score DESC,url"""))
        save_csv(stage/'missing_traffic_owners.csv', db.execute("""SELECT url,clicks FROM traffic
            LEFT JOIN inventory USING(url) WHERE clicks>0 AND child IS NULL ORDER BY url"""))
        save_csv(stage/'duplicate_review.csv',db.execute("""SELECT hex(candidate_key) AS group_id,
            kind,id,url,score,featured,clicks, row_number() OVER (
            PARTITION BY candidate_key ORDER BY featured DESC,score DESC,id) AS review_order
            FROM plan WHERE disposition='review_duplicate' ORDER BY group_id,review_order"""))
        report = summary(db)
        save_csv(stage/'core_review.csv',db.execute("""SELECT i.url,t.clicks,i.lastmod,
            CASE WHEN c.url IS NOT NULL THEN 'core' ELSE 'keep_pending_review' END AS disposition
            FROM inventory i LEFT JOIN core c USING(url) LEFT JOIN traffic t USING(url)
            WHERE i.child LIKE 'sitemap-pages-%' ORDER BY i.url"""))
        rows = db.execute("""SELECT 'core' AS segment,url,lastmod FROM core JOIN inventory USING(url)
            UNION ALL SELECT disposition,url,lastmod FROM plan
            WHERE disposition IN ('featured','apis-verified') ORDER BY 1,2""")
        xml = generate_sitemaps(rows, stage/'xml', require_lastmod=False, review_only=True)
        expected = report['core'] + sum(report['proposed'].get(k,0) for k in ('featured','apis-verified'))
        if xml['total'] != expected:
            raise ValueError('URL count differs from policy')
        report['xml'] = xml
        if xml['missing_families'] or xml['missing_lastmod']:
            report['gates'].append('Missing required sitemap family or revision date. Do not submit.')
        if static_root:
            urls = db.execute("""SELECT url FROM core UNION SELECT url FROM plan
                WHERE featured AND disposition='featured' ORDER BY url""")
            staged = stage_static(static_root,stage/'static',(url for url, in urls))
            report['static_count'] = len(staged)
            (stage/'static-map.json').write_text(json.dumps(staged,sort_keys=True))
        else:
            report['gates'].append('Static delivery has not been staged.')
        export_runtime(db,stage/'index-policy.sqlite')
        report['runtime_sha256'] = digest(stage/'index-policy.sqlite')
        (stage/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
        stage.rename(out)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('dist','sitemaps','work','core'):
        parser.add_argument('--'+name, required=True, type=Path)
    parser.add_argument('--pages', type=Path, action='append', default=[])
    parser.add_argument('--as-of', required=True)
    parser.add_argument('--static', type=Path)
    args = parser.parse_args()
    out = args.work.resolve()
    if any(out.is_relative_to(p.resolve()) for p in (BASE, args.dist, args.sitemaps)):
        parser.error('Keep the private working directory outside the repo and the public snapshot')
    os.umask(0o077)
    out.mkdir(exist_ok=True, parents=True)
    with closing(sqlite3.connect(out/'audit.sqlite')) as db:
        setup(db)
        begin(args.dist,args.sitemaps,args.as_of,db)
        core = [line.strip() for line in args.core.read_text().splitlines() if line.strip()]
        if not core:
            parser.error('Select published core URLs for review')
        classify(db,read_clicks(args.pages),core)
        print(json.dumps(export(db,out/'preview',args.static),indent=2))


if __name__ == '__main__':
    main()
