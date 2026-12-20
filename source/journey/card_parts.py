from pathlib import Path
import json,base64
here=Path(__file__).resolve().parent
portable=here.parent.name=='source'
dest=here.parent.parent if portable else here.parents[2]/'outputs/Common-Indices'
out=dest.parent
mvp=dest/'Common-Indices-MVP.html'
def packed_source():
    source=here.parent/'app/build/site.pack'
    if source.is_file():return source.read_bytes()
    embedded=mvp.read_bytes()
    block=embedded.partition(b'<script id="packed" type="application/json">')[2].partition(b'</script>')[0]
    if not block:raise RuntimeError('Missing packed Rust catalog')
    return block
def catalog():return json.loads(packed_source())
def js(obj):return json.dumps(obj,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
def css(all_assets=False):
    paths=sorted((dest/'artwork').glob('*.svg')) if all_assets else [here/'aquifer.svg']
    styles=[(here/'result.css').read_text()]
    for f in paths:
        code=f.stem if all_assets else 'water-1'
        value='data:image/svg+xml;base64,'+base64.b64encode(f.read_bytes()).decode()
        styles.append('.rc-'+code+'{--scene:url("'+value+'")}')
    return '\n'.join(styles)
def renderer(db=None):
    if db is None:
        db={'topics':{'water':['Water','water']},'api':{'water-004':['water',1,'Groundwater temperature and turbidity','Central Ground Water Board','India','Annual readings by monitoring station and district.','No API key required','JSON','agency',1]},'datasetCodes':''}
    return 'const cardIndex='+js(db)+';\n'+(here/'result.js').read_text()
