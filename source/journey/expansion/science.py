"""Research data discovery services. Only the public metadata example is keyless.
Rebuild this editorial snapshot with python3 science.py. All six GET examples
returned the described JSON or XML on 2026-12-20 UTC. No files were accessed.
"""
import gzip
import json
from pathlib import Path


def service(key, name, provider, docs, url, description, inputs, outputs):
    return dict(id='science-'+key, name=name, provider=provider, docs=docs, url=url,
                spec='', description=description, country='Global', topic='science',
                auth='No key', license='', source=docs, updated='', method='GET',
                inputs=inputs, outputs=outputs)


def records():
    yield service('pangaea', 'PANGAEA Earth and environmental metadata', 'PANGAEA',
        'https://wiki.pangaea.de/wiki/Data_Access_and_Reuse',
        'https://ws.pangaea.de/oai/provider?verb=Identify',
        'Inspect the Earth science repository and harvest dataset descriptions using OAI-PMH. Dataset files have separate access conditions.',
        'Set verb=Identify for repository information. Use verb=ListRecords with metadataPrefix=oai_dc for Dublin Core records.',
        'XML with the repository name, base URL and protocol version for Identify. ListRecords returns metadata records and may include a resumption token.')
    yield service('harvard-dataverse', 'Harvard Dataverse search', 'Harvard Dataverse',
        'https://guides.dataverse.org/en/latest/api/search.html',
        'https://dataverse.harvard.edu/api/search?q=rainfall&type=dataset&per_page=1',
        'Find published datasets, locate related files and link to persistent identifiers. Some files require permission.',
        'Set q to a search term and type to dataset, file or dataverse. Use per_page for the page size and start for the offset.',
        'JSON with data.total_count and data.items. Dataset hits include a name, URL and global identifier.')
    yield service('dryad', 'Dryad research dataset search', 'Dryad',
        'https://datadryad.org/help/guides/search',
        'https://datadryad.org/api/v2/search?q=rainfall&per_page=1',
        'Find research data by topic or organization and follow links to a dataset and its versions.',
        'Supply q for text search or org for a URL-encoded ROR identifier. Control pagination with page and per_page.',
        'JSON with total, count, pagination links and dataset objects under _embedded["stash:datasets"].')
    yield service('zenodo', 'Zenodo research record search', 'Zenodo',
        'https://developers.zenodo.org/',
        'https://zenodo.org/api/records?q=rainfall&size=1',
        'Search published research outputs and retrieve citation details. Results can include software and publications alongside datasets.',
        'Set q to a search expression, size to the results per page and page to the desired page. Identify your application in the User-Agent header.',
        'JSON with an array under hits.hits. Records include IDs, metadata, links and a DOI where assigned.')
    yield service('ror', 'Research organization identifiers', 'Research Organization Registry',
        'https://ror.readme.io/docs/api-query',
        'https://api.ror.org/v2/organizations?query=Oxford',
        'Match institutional names to persistent ROR identifiers and disambiguate similar universities. Check client ID guidance for sustained access.',
        'Pass the URL-encoded organization name or identifier in query. The example searches for Oxford.',
        'JSON with number_of_results and items containing ROR IDs, names, locations and other organization metadata.')
    yield service('re3data', 'Registry of research data repositories', 're3data',
        'https://www.re3data.org/api/doc/',
        'https://www.re3data.org/api/v40/repositories',
        'Find repositories for a research topic and follow their metadata links to compare data services.',
        'The index accepts no required inputs. Add query for a text filter or apis[] for a supported API type.',
        'XML list of repositories with IDs, names, links to full repository records and DOIs when available.')


if __name__ == '__main__':
    rows = list(records())
    for field in ('id','name','docs','url'):
        assert len({r[field] for r in rows}) == len(rows)
    assert all(isinstance(s, str) for row in rows for s in row.values())
    blob = ''.join(json.dumps(row, ensure_ascii=False)+'\n' for row in rows).encode()
    Path(__file__).with_suffix('.jsonl.gz').write_bytes(gzip.compress(blob, mtime=0))
    print(len(rows), 'distinct services')
