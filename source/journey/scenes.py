"""Compile a local, static library of reviewed SVGs. No third-party image requests."""
from pathlib import Path
import re,json,xml.etree.ElementTree as ET,hashlib
from art import space, local, nature, studio, civic
from classify import TOPICS
NATURE='weather climate environment animals farming energy oceans space hazards geography transport travel'.split()
STUDIO='code security ai communications culture games sports music film books news photos productivity crypto data'.split()
CIVIC='government law housing business finance economy jobs population health education science commerce industry food'.split()
LOCAL='air water lifestyle statistics'.split()
VIEWS={k:f.draw for group,f in [(NATURE,nature),(CIVIC,civic),(STUDIO,studio),(LOCAL,local)] for k in group}
VIEWS['satellite']=lambda k,v,uid:space.scene(v+1)
def draw(k,v):
    uid=f'{k}{v}_'
    body=VIEWS[k](k,v,uid)
    if k in ('water','satellite'): return body.strip()
    fade=uid+'white'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 144" fill="none">'
        f'<defs><linearGradient id="{fade}"><stop stop-color="#fff"/><stop offset=".42" stop-color="#fff" stop-opacity="0"/></linearGradient></defs>'+body+
        f'<rect width="256" height="144" fill="url(#{fade})"/></svg>')
def checked(svg):
    node=ET.fromstring(svg)
    assert node.attrib['viewBox']=='0 0 256 144'
    assert set(e.tag.split('}')[-1] for e in node.iter()) <= set('svg defs g path circle rect line polyline polygon stop ellipse linearGradient radialGradient clipPath mask use'.split())
    ids=set()
    for e in node.iter():
        if 'id' in e.attrib:
            assert e.attrib['id'] not in ids
            ids.add(e.attrib['id'])
        for name,val in e.attrib.items():
            assert not name.startswith('on') and 'javascript:' not in val and 'http' not in val
            if name.endswith('href'):assert val.startswith('#')
    for name in re.findall(r'(?:url\(#|href="#)([\w-]+)',svg):assert name in ids
def library(out):
    assert set(VIEWS)==set(TOPICS)
    out.mkdir(exist_ok=True,parents=True)
    hashes=set()
    for k in TOPICS:
        for v in range(4):
            body=draw(k,v)
            checked(body)
            h=hashlib.sha256(body.encode()).hexdigest()
            assert h not in hashes
            hashes.add(h)
            (out/f'{k}-{v+1}.svg').write_text(body)
    print('Verified',len(hashes),'illustrations')
if __name__=='__main__': library(Path(__file__).resolve().parent/'scenes')
