"""Create the responsive ink-and-paper lake panorama. All elements are decorative."""
import random
from pathlib import Path
rnd=random.Random(193)
s=['''<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 1600 390" preserveAspectRatio="none" fill="none">
<defs>
 <linearGradient id="sky" x2="0" y2="1"><stop stop-color="#fdfcf8" stop-opacity="0"/><stop offset=".63" stop-color="#eaf4ee"/><stop offset="1" stop-color="#ffeacf"/></linearGradient>
 <linearGradient id="sea" x2="0" y2="1"><stop stop-color="#daf0e7"/><stop offset="1" stop-color="#a4d9d3"/></linearGradient>
 <linearGradient id="sun" x2="0" y2="1"><stop stop-color="#ffc478"/><stop offset="1" stop-color="#ffda9c"/></linearGradient>
 <g id="pine"><path d="M0 0v-30" stroke="#2c5850" stroke-width="1.9"/><path d="M0-55l-7 21 3-1-6 13 4-1-7 15 13-2 11 1-7-13 5 1-6-14 3 1z"/><path d="m0-53-7 19 3-1-6 13 4-1-7 15L0-11Z" fill="#143f42" opacity=".22"/></g>
 <g id="cloud" fill="#fffefa"><path d="M0 0q10-10 25-7c13-29 51-33 69-7 22-9 30 8 35 11 12 0 19 2 22 4Z"/><path d="M33 8h90l-49 3z"/></g>
 <g id="bird" stroke="#345e5a" stroke-width="2" stroke-linecap="round"><path d="M0 0q8-2 13 6 2-7 11-10"/></g>
 <g id="wind"><path fill="#507f7d" d="M-2 85 0 0l3 85Z"/><path fill="#5f9793" d="M0 0Q-7-14 1-48L3-16Z M0 0q12-2 42 25L13 11Z M0 0q-3 10-42 24l26-18Z"/><circle r="3" fill="#356d6d"/></g>
 <g id="boat"><path d="M0 0h43l-6 6H7Z" fill="#275e61"/><path d="M6-4l22-38v38Z" fill="#fffcf3"/><path d="M31-34v30h11Z" fill="#ee9358"/><path d="M29 0v-45" stroke="#355b58" stroke-width="1.4"/><path d="M-8 10h62M4 13h22" stroke="#fcf9e8" stroke-width="2"/></g>
</defs>
<path fill="url(#sky)" d="M0 0h1600v301H0z"/>
<circle cx="577" cy="231" r="55" fill="url(#sun)"/>
<path fill="#fffcf0" d="m466 211 132-1-65 5zm90 9 148-1-129 4z"/>
<use xlink:href="#cloud" transform="translate(106 100) scale(1 .88)"/><use xlink:href="#cloud" transform="translate(352 164) scale(.65)"/>
<use xlink:href="#cloud" transform="translate(1013 197) scale(.9 .63)"/><use xlink:href="#cloud" transform="translate(1346 93) scale(1.2 .92)"/>
<use xlink:href="#bird" transform="translate(738 193) scale(.68)"/><use xlink:href="#bird" transform="translate(702 170) scale(.82) rotate(-8)"/><use xlink:href="#bird" transform="translate(659 188) scale(.5) rotate(9)"/>
<use xlink:href="#bird" transform="translate(1180 124) scale(.68)"/><use xlink:href="#bird" transform="translate(1205 105) scale(.88)"/>
<path fill="#c8e1dc" d="M0 163 122 88 194 178 247 148 302 184 347 172 446 226 521 203 645 247 725 223 823 267 965 210 1016 219 1180 165 1212 178 1341 142 1438 183 1600 118V292H0Z"/>
<path fill="#a0c9c6" d="M0 110 40 138 99 85 142 121 175 128 201 159 246 126 277 150 310 164 371 221 456 189 538 228 562 225 698 268 774 248 901 267 1128 210 1184 226 1427 160 1600 190V284H0Z"/>
<path fill="#edf7ef" d="M61 119 99 85l43 36-29-10-6 5-9-17-4 10-16 2zM207 155l39-29 31 24-16-2-12-9-2 10-9-6-5 7-10-2Z"/>
<path fill="#74acad" d="m0 92 49 34 27 40 20-7 49 38 49-17 111 50 94-24 69 28 37-3 49 21 101 17 103 17H0Z"/>
<path fill="#76ae9c" d="m1600 101-114 74-65 6-167 72-96-13-111 27-117 9-69 11h739Z"/>
<path fill="#98c6b1" d="M266 248q98-44 205 9 126 30 339 19l28 14H266Z"/>
<use xlink:href="#wind" transform="translate(436 180) scale(.89)"/><use xlink:href="#wind" transform="translate(497 207) scale(.64)"/>
<use xlink:href="#wind" transform="translate(385 192) scale(.69)"/>
<path d="M0 283h1600v107H0z" fill="url(#sea)"/>''']
def add(item):s.append(item)
def place(name,x,y,scale,color):
    add(f'<use xlink:href="#{name}" transform="translate({x} {y}) scale({round(scale,2)})" fill="{color}"/>')
for i in range(66):
    x=rnd.randrange(220,1460); y=rnd.randrange(286,389)
    add(f'<path d="M{x} {y}h{rnd.randrange(6,62)}" stroke="{rnd.choice(["#eff8e9","#85c2c0","#fffefa"])}" stroke-width="1.6" opacity=".77"/>')
for i in range(16):
    x=rnd.randrange(540,590);y=rnd.randrange(288,383)
    add(f'<path d="M{x} {y}h{rnd.randrange(12,59)}" stroke="#fff4d2" stroke-width="2"/>')
# A long, low viaduct on the distant shore.
add('<path d="M752 277h384v3H752z" fill="#679d96"/>')
for x in range(764,1111,33):add(f'<path d="M{x} 278v9" stroke="#639a94" stroke-width="3"/>')
add('<path fill="#448880" d="M0 150Q125 231 202 209T409 253L530 278l74 6H0Z"/>')
for x in range(10,415,7):
    y=210+int(x*.16)-rnd.randrange(1,12)
    place('pine',x,y,rnd.uniform(.3,.78),'#40857b')
add('<path fill="#85b98e" d="M0 235Q207 197 376 254T660 289H0Z"/>')
add('<path fill="#b9ce83" d="M130 285Q258 217 417 273L560 293H0Z"/>')
for x in range(1050,1480,18):
    h=rnd.randint(18,64)+int((x-1050)/10); w=rnd.randint(13,24); y=284-h
    add(f'<path fill="{rnd.choice(["#a4c4b7","#9cc6bf","#92b9b6"])}" d="M{x} 284v-{h}h{w}v{h}Z"/>')
for x,w,h,c in [(1105,24,38,'#85b1ab'),(1140,25,68,'#438983'),(1174,43,49,'#f8cd92'),(1230,31,102,'#528e91'),(1258,33,80,'#a7d4c6'),(1312,49,133,'#397978'),(1371,47,91,'#e7a071'),(1421,32,156,'#518888'),(1453,50,112,'#9bccbd'),(1513,53,130,'#397374')]:
    add(f'<path fill="{c}" d="M{x} 284v-{h}h{w}v{h}Z"/><path opacity=".17" fill="#194856" d="M{x+w-10} 284v-{h}h10v{h}Z"/>')
    if h>90:add(f'<path stroke="{c}" stroke-width="2" d="M{x+10} {284-h}v-20"/><rect x="{x+5}" y="{276-h}" width="{w-12}" height="9" fill="{c}"/>')
    for a in range(5,w-11,9):
        for b in range(6,h-10,12):
            add(f'<path d="M{x+a} {284-h+b}v6" stroke="{rnd.choice(["#f8e7ba","#fff8da","#205d65"])}" opacity=".66" stroke-width="4"/>')
add('''<path fill="#568e79" d="M1030 279q105-49 215-12 94-70 355-79v116l-344-5-26-9-272-1z"/>
<path fill="#264f57" d="M1258 281h342v25h-439Z"/>
<path fill="#f2cc87" d="M128 271v-25l24-14 23 14v25zM308 277v-17l14-13 19 13v17z"/>
<path fill="#c66f47" d="m121 247 30-21 31 21h-9l-22-13-19 13zm181 14 20-19 24 19z"/>
<path fill="#43746b" d="M150 253h7v15h-7zM323 266h5v10h-5Z"/>
<path fill="#357668" d="M0 222q207 2 289 48l182 26H0Z"/>
<path fill="#306760" d="M1600 224q-150-9-280 71l-104 18 384 14Z"/>''')
for x in range(1060,1600,8):
    y=287-round((x-1060)*.09)
    add(f'<circle cx="{x}" cy="{y-rnd.randrange(12)}" r="{rnd.randrange(6,16)}" fill="{rnd.choice(["#377b69","#4b8a70","#5d946d"])}"/>')
place('boat',925,313,.74,'none');place('boat',733,363,1.18,'none')
add('''<path fill="#76aa79" d="M0 266q202-33 342 26l153 20-151 9 45 15L0 377ZM1600 260q-134-4-271 43l-117 29 388 35Z"/>
<path fill="#367969" d="M0 246Q213 271 371 333L252 347l188 52H0ZM1600 255q-140-15-228 60l-166 66 394 20Z"/>
<path fill="#245b55" d="M0 280q320 30 468 110H0Zm1600 5q-125-26-275 49l-204 56h479Z"/>''')
for side in (0,1):
    for layer in (0,1):
        for d in range(6,333 if not layer else 266,rnd.randrange(14,23)):
            x=1600-d if side else d
            y=round(299+d*.21)+layer*50
            sc=rnd.uniform(.9,2.1)*(1.28-d/390)
            place('pine',x,y,sc,rnd.choice(['#256656','#29715f','#205b51'] if not layer else ['#114a46','#1c534b','#1c4944']))
for x,y,scale in [(28,347,4.2),(78,340,2.9),(208,366,2.35),(1557,365,3.7),(1486,364,2.3),(1369,379,1.4)]:place('pine',x,y,scale,'#194b46')
for side in (0,1):
    for d in range(0,350,7):
        x=1600-d if side else d
        y=351+d//7
        add(f'<circle cx="{x}" cy="{y}" r="{rnd.randint(12,27)}" fill="{rnd.choice(["#1e564b","#2f7162","#397b5c"])}"/>')
    for i in range(30):
        d=rnd.randrange(280); x=1600-d if side else d
        y=rnd.randint(365,397)
        add(f'<path d="M{x} 395l{rnd.randrange(-14,14)} -33" stroke="#70a270" stroke-width="2"/><circle cx="{x}" cy="{y}" r="{rnd.randrange(2,5)}" fill="{rnd.choice(["#e79f46","#f9ca73","#fdf1ad"])}"/>')
add('</svg>')
if __name__=='__main__':
    Path(__file__).with_name('atlas.svg').write_text('\n'.join(s))

