"""Build Korea's service catalog with python3 asia.py (or python3 asia.py <file.csv>).

Source is the Ministry's July 3 2026 catalog snapshot. The date identifies the
snapshot, not the last service update. The service pages may change or retire.
Keep official Korean labels. Request/response fields are human-readable catalog
labels aggregated across operations, not wire parameter names or sample values.
"""
import csv
import gzip
import io
import json
import re
import sys
import unicodedata
import urllib.request
from pathlib import Path

SOURCE = 'https://www.data.go.kr/data/15121937/fileData.do'
CSV = 'https://www.data.go.kr/cmm/cmm/fileDownload.do?atchFileId=FILE_000000003671255&fileDetailSn=1'
OUT = Path(__file__).with_name('asia.jsonl.gz')
TERMS = {
    '수질': 'water quality', '지하수': 'groundwater', '하천': 'river', '기상': 'weather',
    '대기': 'air', '미세먼지': 'air pollution', '해양': 'ocean', '수자원': 'water resources',
    '관광': 'tourism', '교통': 'transport', '도로': 'roads', '주차': 'parking',
    '버스': 'bus', '철도': 'rail', '항만': 'port', '항공': 'aviation', '산림': 'forests',
    '교육': 'education', '복지': 'welfare', '병원': 'hospital', '약품': 'medicine',
    '의료': 'healthcare', '암센터': 'cancer', '보건': 'health', '환자': 'patient',
    '식품': 'food', '농업': 'agriculture', '공원': 'parks', '학교': 'school',
    '수산': 'fisheries', '환경': 'environment', '가족': 'family', '청소년': 'youth',
    '인구': 'population', '통계': 'statistics', '금융': 'finance', '문화': 'culture',
    '전력': 'electricity', '에너지': 'energy', '재난': 'disaster', '안전': 'safety',
    '부동산': 'real estate', '도서관': 'library', '공공행정': 'public administration',
    '기업': 'business', '고용': 'employment', '경마': 'horse racing',
    '부산': 'Busan', '서울': 'Seoul', '제주': 'Jeju', '인천': 'Incheon',
}


def clean(value):
    return ' '.join(value.replace('\x00', '').split()).strip(', ')


def canonical(value):
    value = unicodedata.normalize('NFKC', value).casefold()
    value = re.sub(r'(?i)(?:\b(?:v|ver\.?|버전)\s*\d+(?:\.\d+)?|\d+\.0|_gw\b|json|xml|openapi|조회서비스|서비스)', '', value)
    return re.sub(r'[\W_]', '', value)


def normalize(rows):
    selected = {}
    for row in rows:
        if len(row) != 12:
            continue
        pk, name, tags, provider, agency, kind, mode, fmt, inputs, outputs, _, _ = map(clean, row)
        # Legacy rows include retired pages and duplicate gateway migrations.
        if kind != 'API' or mode != 'REST' or not re.fullmatch(r'15\d{6}', pk) or int(pk) < 15050000:
            continue
        if not all((name, provider, agency, inputs, outputs, tags)) or fmt not in ('JSON', 'XML', 'JSON+XML'):
            continue
        if re.search(r'종료예정|폐지예정|중단예정|테스트용', name):
            continue
        name = name.replace('_GW', '').replace('_', ' ')
        name = clean(name)
        identity = (agency, canonical(name.removeprefix(provider)))
        if not identity[1]:
            continue
        topics = [english for korean, english in TERMS.items() if korean in name+' '+tags]
        auth = 'API key' if re.search(r'인증키|서비스키|servicekey', inputs.replace(' ', ''), re.I) else ''
        selected[identity] = dict(
            id='kr-'+pk, name=name, provider=provider,
            docs=f'https://www.data.go.kr/data/{pk}/openapi.do',
            url='', spec='', country='South Korea', topic=', '.join([tags, *topics]),
            description=f'{provider} publishes a REST API covering {tags.replace(",", ", ")}. Response format: {fmt.replace("+", " and ")}.',
            auth=auth, license='', source=SOURCE, updated='2026-07-03', method='',
            inputs=inputs, outputs=outputs)
    return sorted(selected.values(), key=lambda r: r['id'])


def write(rows):
    records = normalize(rows)
    if len(records) < 5000 or len(set(r['id'] for r in records)) != len(records):
        raise ValueError('Unexpected service count or duplicate ID, inspect catalog before replacing snapshot.')
    tmp = OUT.with_suffix('.tmp')
    with gzip.GzipFile(filename=str(tmp), mode='wb', mtime=0) as f:
        for r in records:
            f.write((json.dumps(r, ensure_ascii=False, separators=(',', ':'))+'\n').encode())
    tmp.replace(OUT)
    print(len(records), 'Korean REST APIs')


if __name__ == '__main__':
    with (open(sys.argv[1], 'rb') if len(sys.argv) > 1 else
          urllib.request.urlopen(urllib.request.Request(CSV, headers={'Referer': SOURCE}), timeout=180)) as raw:
        data = csv.reader(io.TextIOWrapper(raw, encoding='cp949'))
        if next(data)[:2] != ['목록키', '목록명']:
            raise ValueError('Unexpected data.go.kr schema')
        write(data)
