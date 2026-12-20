"""Freshwater, monitoring and illustrated field notebooks."""
from pathlib import Path
import math
PALETTES=[
  ('#E7F3EF','#FFDE8C','#7FBBAB','#256C6D','#16565C','#FF8F5E'),
  ('#FFE8D6','#FFB968','#87AEB1','#516988','#243D5C','#F0605C'),
  ('#E4EEFF','#FFC961','#85BBCE','#337BA3','#0B4970','#F08746'),
  ('#F4E5F4','#FFAE76','#B0ABC7','#596A8A','#2B3F64','#F17A5F')]
def disc(x,y,r,c):return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}"/>'
def block(x,y,w,h,c,r=0):return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}"/>'
def path(c,p):return f'<path fill="{c}" d="{p}"/>'
def pen(c,p,w=1.5):return f'<path stroke="{c}" stroke-width="{w}" fill="none" stroke-linecap="round" stroke-linejoin="round" d="{p}"/>'
def draw(key,v,uid):
    sky,sun,light,mid,ink,accent=PALETTES[v]
    if key=='water':
        raw=(Path(__file__).parents[1]/'aquifer.svg').read_text()
        if not v:return raw
        raw=raw.replace('#DFF2EF',sky).replace('#FFC664',sun).replace('#92C4AF',light).replace('#328B7D',mid)
        raw=raw.replace('#126B5E',ink).replace('#61BFBE',['','#69A8BC','#5DB1CF','#788FD1'][v])
        raw=raw.replace('cx="141" cy="52" r="20"',f'cx="{116+v*9}" cy="{39+v*7}" r="{13+v}"')
        before=raw[:raw.index('<!-- A raised')]
        after=raw[raw.index('<use href="#poplar"'):]
        # Alternative monitoring structures on the same stretch of river.
        if v==1:
            obj=block(174,60,34,24,'#FFEAC6')+block(194,60,14,24,'#C99562')
            obj+=path(ink,'M167 61L184 43H199L213 61Z')+path(accent,'M182 43H200L215 60H197Z')
            obj+=block(180,67,8,17,ink)+block(198,66,6,7,ink)+pen(ink,'M203 46V30M199 33h8')
            obj+=pen('#fff','M181 57h6M183 54h2')
        elif v==2:
            obj=pen(ink,'M181 82V45M205 82V45M181 73L205 56M205 73L181 56',3)
            obj+=block(172,49,42,8,ink,1)+path(accent,'M166 50L193 32L219 50Z')+path('#FFA95C','M193 32L219 50H203Z')
            obj+=block(173,69,38,14,'#d9d0b3')+block(196,69,15,14,'#a69886')+block(171,65,42,5,'#FFEDCB')
            obj+=pen(ink,'M193 53V64M179 76h13M200 79h9')+block(189,57,8,6,mid)
        else:
            obj=block(182,40,8,46,'#fff5d2')+block(190,40,3,46,mid)
            obj+=''.join(block(182,44+j*5,6 if j%2==0 else 3,2,ink) for j in range(8))
            obj+=block(178,37,19,6,accent,1)+pen(ink,'M187 37V30M194 24Q202 30 194 36M198 20Q210 30 198 40')
            obj+=disc(187,30,3,ink)
        return before+obj+after
    plate=([f'<defs><linearGradient id="{uid}sky" x1="0" x2=".15" y1="0" y2="1"><stop stop-color="#fff"/><stop offset=".38" stop-color="{sky}"/><stop offset=".8" stop-color="#fff5d1"/></linearGradient></defs>',block(0,0,256,144,f'url(#{uid}sky)'),disc([112,218,130,185][v],[46,42,54,35][v],18,sun)])
    plate+=[path('#fff','M64 42q10-6 16-4q8-9 17-4q9-4 18 6l10 2ZM175 24q10-5 19-4q12-12 24-3q11-1 19 7Z'),path(light,'M0 74Q60 44 111 74T220 58T280 72V144H0Z'),path(mid,'M0 87Q81 61 126 86Q174 71 256 62V144H0Z')]
    if key=='air':
        for j in range(13):
            x=50+j*17
            h=13+(j*27+v*11)%40
            plate.extend([block(x,102-h,15,h,mid if j%2 else ink),block(x+2,100-h,8,2,light)])
            plate.extend(block(x+2+t*4,106-h+k*6,2,3,sun if k%2 else sky) for k in range((h-6)//6) for t in range(3))
        plate += [path('#76B47B','M0 104Q107 84 159 99T256 93V144H0Z'),path('#307E65','M0 123Q116 101 176 114T256 101V144H0Z'),
          pen(ink,'M174 114V24M164 119H184M161 44H186',4),block(160,54,30,33,'#fff3d4',3),block(165,59,20,14,ink,2),pen('#74E1C0','M167 67h3l2-5 4 8 3-5h4'),block(166,76,5,4,accent,1),block(174,76,9,4,mid,1)]
        for i in range(3):
            plate += [f'<g transform="rotate({i*120+v*30} 174 25)">',pen(ink,'M174 25h16',2),disc(190,25,4,mid),'</g>']
        plate += [disc(174,25,3,ink),pen('white','M84 44h52c16 0 14-16 4-11M91 51h29c15 0 13 14 5 10M208 44h20c12 0 10-12 3-9',2)]
    else:
        plate += [path(ink,'M0 103Q64 77 140 97T256 70V144H0Z'),block(0,115,256,29,'#E6BB88'),block(0,117,256,4,'#FBDCAF'),path('#C99871','M95 131Q114 119 240 126L223 135H90Z')]
        if key=='statistics':
            plate += [block(123,36,104,80,ink,5),block(127,40,96,69,'#fff9ea',3),block(155,116,38,11,mid),block(149,124,50,4,ink,1)]
            for i,h in enumerate(([21,35,24,44],[39,23,47,52],[8,18,28,35],[32,39,23,36])[v]):
                plate += [block(138+i*20,102-h,11,h,[light,mid,accent,ink][i],1)]
            plate += [pen(ink,'M135 102h81'),pen(accent,'M138 72L164 59L184 66L209 48M202 49L209 48L208 55',2)]
            for x,y in [(138,72),(164,59),(184,66),(209,48)]:
                plate += [disc(x,y,3,'#FFF7E5'),disc(x,y,2,accent)]
            plate += [path('#FFFFE9','M124 128h27l10 10h-33Z'),pen(mid,'M129 131h18m-16 3h13',1)]
        else:
            plate += [block(103,114,63,11,mid,2),block(104,107,57,8,'#fff2bf',2),block(106,103,55,4,accent,1),
              block(144,112,58,10,ink,1),block(148,114,53,6,sky),block(141,103,54,9,accent,2),block(144,105,51,5,'#FFE6BF'),
              pen('#fff9e9','M191 77C225 70 220 100 191 96',6),path('#fff9e9','M153 71H201C201 117 153 117 153 71Z'),disc(177,85,7,accent),
              pen('#FFF','M169 66Q177 61 169 53T171 39M182 66Q191 61 184 54T187 41',2),
              pen(ink,'M204 125Q194 100 218 81Q218 110 204 125'),path(mid,'M203 119Q184 81 204 78Q222 86 203 119Z'),
              block(193,117,21,12,accent,3)]
    plate += [path(ink,'M256 144H224Q225 119 238 120Q239 107 256 105Z'),path(mid,'M256 144H238Q242 112 254 119Z'),path(light,'M249 144L225 122Q235 125 241 130Q234 118 237 109Q244 116 248 137L255 120L252 144Z')]
    return ''.join(plate)
