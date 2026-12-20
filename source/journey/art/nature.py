"""Small vector landscapes for Common Indices. All coordinates in a 256 by 144 artboard."""
from math import cos, sin, pi

TEAL='155552'
PINE='0d4849'
IVORY='fff8de'
SALMON='ed704e'
YELLOW='ffc254'


def col(c):
    return c if c.startswith('url(') or c=='none' else '#'+c


def path(c,d):
    return f'<path d="{d}" fill="{col(c)}"/>'


def pen(c,d,w=1.5):
    return f'<path d="{d}" stroke="{col(c)}" fill="none" stroke-linecap="round" stroke-linejoin="round" stroke-width="{w}"/>'


def dot(c,x,y,r):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{col(c)}"/>'


def rect(c,x,y,w,h,r=0):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{col(c)}"/>'


def group(art,x=0,y=0,size=1,angle=0):
    return f'<g transform="translate({x} {y}) scale({size}) rotate({angle})">{art}</g>'


def sky(uid,top,base):
    return (f'<defs><linearGradient id="{uid}air" x2="0%" y2="100%">'
            f'<stop stop-color="#{top}"/><stop offset=".64" stop-color="#{base}"/>'
            f'</linearGradient></defs>'+rect(f'url(#{uid}air)',0,0,256,144))


def mist(x,y,s=1,c='ffffff'):
    return group(path(c,'M-31 0Q-27-4-19-4Q-15-11-8-8C-4-18 12-16 13-6Q22-10 25-3Q33-3 35 0Z'),x,y,s)


def birds(x,y,s=1):
    return group(pen(TEAL,'M-15 8q4-1 6 3 1-4 6-6M0 0q6 0 8 5 2-6 9-7M16 12q4-1 6 2 1-4 5-5',1.6),x,y,s)


def pine(x,y,s,c):
    return group(path(c,'M-1 0v-6h-11l7-12h-4l6-12h-4L0-45l7 15H4l6 12H6L12-6H1V0Z')+
                 '<path fill="#012f36" opacity=".19" d="M0-44l7 14H4l6 12H6L12-6H0Z"/>',x,y,s)


def oak(x,y,s,c):
    return group(path(c,'M-14-25Q-17-34-11-39C-11-55 10-55 11-39Q18-34 14-28C21-9-15-7-14-25Z')+
                 pen(TEAL,'M0 0v-34m0 12-8-9m8 5 6-10',2),x,y,s)


def grass(x,y,s=1,c='91ca78'):
    return group(path(c,'M-6 0Q-10-10-17-14Q-7-12-3-6Q-7-18-3-27Q3-13 1-7Q7-20 16-20L6-5Q13-10 18-9L9 0Z'),x,y,s)


def land(v):
    a,b,c,d=[('a4cec0','62b2a0','40957b','98c977'),('a6c5c1','69a19d','338589','91cfa1'),
             ('c4c5ad','8cac81','3f9278','dbd467'),('aec7d9','7ba2ba','448998','72b59d')][v]
    return (path(a,'M0 104V61Q44 37 105 74T210 61Q237 48 256 57V110Z')+
            path(b,'M0 110V86Q58 45 127 71T225 70Q248 57 256 58V106Z')+
            path(c,'M0 86Q55 71 158 86Q200 91 256 76V127H0Z')+
            path(d,'M0 84Q51 79 147 90Q211 98 256 87V144H0Z'))


def foothills(v):
    return path(['449c69','337f74','82a246','39838b'][v],'M0 106Q83 88 147 107T256 92V144H0Z')+path(
        ['1e785e','1d6763','387756','276372'][v],'M0 128Q132 128 256 107V144H0Z')


def foreground(v):
    return (path([PINE,'104652','194e41','1d4160'][v],'M0 100Q82 112 125 144H0ZM170 144Q227 129 256 112V144Z')+
            grass(221,146,.85,['97ca6d','72b396','f2b446','7daeb0'][v])+grass(89,146,1,TEAL)+grass(238,143,1.28,PINE))


def lake(v):
    return (rect(['64bdb5','5fb6c0','7ebaba','6499bc'][v],0,91,256,53)+
            path('e7f7df','M0 91H256L196 93L73 94ZM93 96h106l-88 2ZM102 102h51l-22 2ZM83 111h56l-18 2Z')+
            pen('d6f1e6','M198 97h18m-65 5h22m-52 16h13m5 0h31m-65 9h29m16 10h38m6-12h26m14-15h11M61 102h28M187 113h7',1.25)+
            path('33969b','M62 143L102 131H127L106 135H146L189 143ZM180 132l56-7-21-3 41-9V144H175L218 133Z'))


def rays(x,y,r,c):
    return ''.join(pen(c,f'M{round(x+cos(t)*(r+5))} {round(y+sin(t)*(r+5))}l{round(cos(t)*5)} {round(sin(t)*5)}',2.3)
                   for t in [i*pi/8 for i in range(16)])


def cloud(x,y,s=1,c='ffffff',shadow='bedcdd'):
    return group(path(c,'M-35 0C-56-4-51-33-30-31C-26-46-12-48-5-44C5-70 48-56 42-24C63-21 61-1 45 0Z')+
                 path(shadow,'M-42-4Q-32-14-19-10Q-12-24 0-16Q9-27 23-17Q31-23 41-16Q53-17 55-9Q55 0 44 0H-34Q-39 0-42-4Z'),x,y,s)


def storm(v):
    return (cloud(156,52,.9,'8e9abb','65759e')+cloud(192,61,.9,'7887a8','455e88')+
            ''.join(pen('c0e7f0',f'M{x} {60+i%3*4}l-10 19',2) for i,x in enumerate(range(124,248,12)))+
            path('fff382','M180 46L149 87H168L150 119L199 74H177L199 46Z'))


def weather(v):
    if v==0:
        heavens=dot(YELLOW,169,45,26)+rays(169,45,26,'ffb144')+cloud(199,79,.89)+mist(84,47)
    elif v==1:
        heavens=mist(109,37,1.6,'edf9fa')+cloud(159,50,.75,'effbff','bcd3e0')+cloud(186,62,1,'8ba8be','497a9b')
        heavens+=''.join(pen('247699',f'M{x} {67+(x%7)}l-7 14m-3 7-3 6',2.6) for x in range(143,235,12))
    elif v==2:
        heavens=''.join(pen(c,f'M{97+i*6} 84a{68-i*6} {68-i*6} 0 0 1 {136-i*12} 0',6.4) for i,c in enumerate(('e97968','ffac5e','ffda68','7fc58b','53afbf','9e91cb')))
        heavens+=cloud(97,85,.7)+cloud(226,90,.72)+birds(141,58,.7)
    else:
        heavens=dot('fff0b3',187,39,27)+dot('94b6d7',199,31,23)+cloud(156,71,.8,'dbe6ee','abbdd2')
        heavens+=''.join(group(pen('ffffff','M0-7V7M-6-3 6 3M-6 3 6-3',2.6),x,y,s) for x,y,s in [(108,22,.6),(237,46,.7),(158,18,.6),(118,92,.7),(185,89,1),(154,102,.7),(206,70,.6)])
    return (land(v)+foothills(v)+pine(84,123,.97,TEAL)+pine(65,118,1.4,PINE)+pine(246,118,1.18,TEAL)+
            heavens+path('ebf4e8' if v==3 else '77b589','M88 144Q143 132 187 126T256 98V144Z')+foreground(v))


def mountain(x,y,s,c,sh):
    return group(path(c,'M-83 0-25-44-20-43 0-75 13-58 18-58 33-38 41-36 84 0Z')+
                 path(sh,'M0-75 13-58 18-58 33-38 41-36 84 0H7L21-10-3-37 3-48-4-50Z')+
                 path('ffffff','M-40-33-25-44-20-43 0-75 13-58 18-58 33-38 18-46 20-38 5-52-4-43-5-54-18-36-26-39Z')+
                 path('c6e9eb','M0-75 13-58 18-58 33-38 18-46 20-38 5-52-1-60Z'),x,y,s)


def climate(v):
    c=['72bbbf','689fc3','c3a2af','7095b5'][v]
    sh=['328691','387496','897197','405381'][v]
    b=mountain(113,95,.79,'a0c8cf',c)+mountain(239,96,.92,c,sh)+mountain([179,156,197,168][v],99,[1.17,1.02,1.12,1.19][v],c,sh)
    b+=path(sh,'M0 72L117 91 156 84 213 92 256 78V120H0Z')+lake(v)
    if v in (1,3):
        b+=path('f5ffff','M65 120L92 112 109 92 124 101 136 73 162 62 169 88 191 83 209 99 233 108 215 120Z')+path(
            'a1dfeb','M109 92l10 15 9 1 8-35 11 31 15-42 7 26 22-5 18 16 24 9-84 9-74-1Z')+path(
            '418fa6','M92 112L149 117 233 108 214 122 137 128Z')+pen('ffffff','M125 132h66m-7-9h34m-128 0h19')
    else:
        b+=path('ffffff','M111 94Q153 89 207 94L174 98 139 97ZM81 105l47-2 1 3-40 3Z')
        for i,x in enumerate((65,92,106,236,249)):
            b+=pine(x,135-i%2*12,[1.5,1.1,.68,1.12,1.67][i],PINE)
    return b+mist([202,221,118,228][v],48,.87)+foreground(v)


def forest(v):
    a,b,c,d=[('357d68','23675c','79b643','abcb60'),('34766c','075247','438458','90c75e'),
             ('955744','603e3b','e6713e','ffbc4a'),('397586','1b5157','72b8a8','aecdd4')][v]
    tree=oak if v in (1,2) else pine
    scene=land(v)+foothills(v)+birds(115,29,.89)
    for i,(x,s) in enumerate([(90,1.3),(144,1.45),(126,1.8),(237,1.53),(174,1.1),(205,2.03),(157,1.05),(260,2.43)]):
        scene+=tree(x,108,s,[a,c,b,d][i%4])
    scene+=path(c,'M0 115Q137 93 256 106V144H0Z')
    if v%2==0:
        scene+=path('fcdb9a' if not v else 'f2fbf6','M181 104C104 114 231 117 110 144H190C242 119 133 115 185 104Z')
        scene+=tree(224,136,1.35,b)+tree(83,129,2.3,a)
    else:
        scene+=path(b,'M0 108Q80 120 146 133L185 144H0ZM186 144L256 110V144Z')
        for x,h in ((111,89),(187,79),(226,97)):
            scene+=group(path('fffae6','M-5 24V5H2L6 24Z')+path(SALMON,'M-17 3Q0-25 17 3Q17 13-17 3')+dot('fff1c2',3,-3,2)+dot('fff1c2',-6,1,2.7),x,h,.8 if x!=187 else 1.67)
    return scene+foreground(v)



def animals(v):
    ground=land(v)+foothills(v)+oak(68,113,1.6,TEAL)+pine(241,118,1.7,PINE)
    if v==0:
        # A red fox in a meadow.
        a=path('a24f38','M179 124Q105 145 95 85Q107 67 142 96L177 98Z')+path('fff6dd','M93 85Q105 69 143 96L130 91 133 98 113 97 114 106 101 104Z')
        a+=path('e56f37','M150 124Q125 93 168 76L190 77 209 124Z')+path('fff5de','M178 121L165 82H197Z')
        a+=path('e57538','M147 57L150 24 173 43 191 43 214 24 216 57 225 71 182 94 138 71Z')
        a+=path('893b36','M153 50L155 35 166 46ZM197 46L209 35 210 50Z')+path('fffbe6','M138 71Q161 63 182 86Q200 64 225 71L182 94Z')
        a+=dot(PINE,165,63,3)+dot(PINE,199,63,3)+path(PINE,'M175 80H189Q182 94 175 80')
    elif v==1:
        # Kingfisher
        a=pen('874931','M95 139L221 108 259 110',6)+pen('cb733e','M154 103l3 20m18-22 1 16',4)
        a+=path('046b7e','M90 129L138 81C125 36 170 38 178 40C193 0 230 37 215 67L199 95Z')
        a+=path('ffb34f','M131 103Q157 78 217 50L207 78Q198 134 131 103')
        a+=path('53bfc7','M117 110Q143 40 192 54Q176 112 117 110Z')+path('137d93','M119 109L176 75Q159 108 119 109')
        a+=path(PINE,'M209 44L250 52 212 56Z')+dot(IVORY,203,39,7)+dot(PINE,205,39,4)+pen('ffeec6','M186 54q8 6 20 3',5)
    elif v==2:
        # Butterflies
        def butterfly(x,y,s,r):
            side=path(PINE,'M0 2C-54-92-70 21-33 12C-58 44-16 52 0 10Z')+path('fa8f45','M-3-2Q-32-52-44-32Q-57 8-3 8ZM-6 12Q-36 5-32 28Q-24 46-6 12Z')
            side+=pen('8d4227','M-3 6L-37-20M-9 3L-24-1M-15 18L-20 27',1.9)+dot(IVORY,-38,-28,3.5)+dot(IVORY,-42,-16,2)
            return group(side+f'<g transform="scale(-1 1)">{side}</g>'+pen(PINE,'M0-10V20',5)+pen(PINE,'M-9-21Q-2-19 0-7 3-19 8-21'),x,y,s,r)
        a=butterfly(178,64,1.05,-14)+butterfly(99,71,.4,17)+grass(145,133,1.5,TEAL)
    else:
        ground=land(v)+lake(v)
        a=path('1b5768','M64 110Q103 54 151 80Q152 37 198 41Q239 47 239 92Q213 132 96 112Z')+path('1b5768','M101 96Q74 95 59 53Q78 50 89 67Q86 44 115 36Q110 85 101 96')
        a+=path('beeddc','M101 106Q178 98 188 89Q206 75 238 91Q222 129 130 113Z')+dot('ffffff',201,72,7)+dot('194256',202,72,4)+pen(PINE,'M215 82Q218 87 226 84',2)
        a+=pen('59bbc6','M157 58Q155 20 135 27M167 50Q170 10 182 21M156 38Q131 5 118 30',4)+dot('59bbc6',123,40,3)+path('53aec0','M45 104Q88 121 142 108T256 99V119Q187 111 113 123Z')
    return ground+a+foreground(v)


def fields(v):
    return land(v)+path('f4d476','M0 108Q125 83 256 90V144H0Z')+''.join(path('bf883f' if v%2==0 else '6c9d4a',f'M{149+4*i} 94L{154+29*i} 144h15Z') for i in range(-6,5))


def farming(v):
    b=fields(v)+oak(92,95,1,'5e9e55')+birds(118,23,.8)
    if v%2==0:
        c=SALMON if v==0 else '3d755d'
        b+=rect('ffedc7',202,46,23,50)+path('83aba0','M216 46H226V96H216Z')+path(PINE,'M200 47Q213 17 227 47Z')
        b+=path(c,'M117 97V66L137 43H186L203 66V97Z')+path('fff6d7','M117 97V66L140 43 161 66V97Z')
        b+=path(c,'M121 97V67L140 48 157 67V97Z')+path('803835','M131 97V75H148V97Z')
        b+=pen(IVORY,'M131 75H148V97H131ZM132 76L147 96M132 96L147 76M121 69H157')
        b+=path(PINE,'M113 68L137 40H185L206 68H159L138 47 119 68Z')
        b+=rect(IVORY,135,59,8,7)+rect(IVORY,170,75,8,8)+rect(IVORY,186,75,8,8)+oak(238,98,1.1,TEAL)
        if v==2:
            b+=pen(TEAL,'M95 101L105 46 112 101M96 89L111 73M96 74L111 89',2.5)
            b+=group(''.join(group(path(IVORY,'M0 0L-4-27H5L4-12Z'),angle=i*45) for i in range(8))+dot(SALMON,0,0,4),105,46)
    else:
        c=['',SALMON,'','42974f'][v]
        b+=pen(PINE,'M199 80V57L204 54M139 97V53H169L179 84',4)+path('b4ece4','M143 58H166L173 79H143Z')
        b+=rect(c,131,51,44,6,2)+rect(c,135,77,82,25,5)+rect(TEAL,207,81,13,15,1)
        b+=pen(IVORY,'M184 84h15m-15 6h15M210 84v9m4-9v9')
        for x,y,r in [(146,98,23),(203,104,16)]:
            b+=dot(PINE,x,y,r)+dot('f9e89b',x,y,r*.64)+dot('d88134',x,y,r*.4)+dot(IVORY,x,y,3)
        b+=oak(235,92,1.2,TEAL)
    return b+foreground(v)


def energy(v):
    b=land(v)+foothills(v)+birds(94,28)
    def wind(x,y,s,r):
        blades=''.join(group(path('fffbed','M0-2Q8-13 1-34L-2-4Z')+pen('499795','M1-33L-2-5',1),angle=i*120) for i in range(3))
        return group(path('fffbed','M-1 0H1L3 62H-3Z')+pen('447c76','M1 0L3 62',.9)+group(blades,angle=r)+dot('1f737c',0,0,3.2),x,y,s)
    def solar(x,y,s):
        return group(pen(PINE,'M3 0L-10 43M32 0V43',3)+path(IVORY,'M0 0H48L37 28H-11Z')+path('325c92','M1 1H46L36 26H-9Z')+
                     pen('8dd7e1','M12 1L2 26M24 1L14 26M36 1L26 26M-2 9H42M-5 18H39',1),x,y,s)
    if v in (0,2):
        b+=wind(103,61,.78,40)+wind(223,50,.88,-38)+wind(165,45,1.22,16+26*v)
    else:
        b+=wind(222,43,.9,10)+wind(117,57,.64,-15)
    if v!=0:
        b+=solar(96,96,.85)+solar(165,78,1.31)
        if v==3:b+=solar(59,84,.8)+solar(234,86,1)
    return b+foreground(v)


def oceans(v):
    b=path('85baba','M0 96V79Q80 58 133 91Q167 87 192 91Q210 74 256 69V96Z')+lake(v)+birds(114,27,.9)
    if v in (0,2):
        base=path('0e555b','M154 106L171 90 185 86 210 90 241 85 256 89V144H212Z')+path('609572','M153 107L171 88 197 86 218 87 256 80V94L182 98Z')
        tower=path(IVORY,'M-14 0L-7-57H7L14 0Z')+path(SALMON,'M-13-9L-11-22H11L13-9ZM-9-35L-8-48H8L9-35Z')+rect(YELLOW,-7,-66,14,11)
        tower+=pen(PINE,'M-11-56H11M-7-56V-66H7V-56M0-77V-72',2)+path(PINE,'M-11-66L0-74 11-66Z')+rect(PINE,-3,-8,6,8,1)
        b+=base+group(tower,204,91,1)
    if v!=0:
        boat=pen(PINE,'M0-52V-8',2)+path(IVORY,'M-4-50L-4-12H-35Z')+path('ea7952','M3-45Q26-26 30-12H3Z')+path(PINE,'M-42-10H38L26 0H-31Z')+path('ffbb44','M0-53V-43L14-48Z')
        b+=group(boat,*[(0,0,0),(169,107,1.62),(109,103,.7),(158,109,1.14)][v])
        if v==3:b+=group(boat,221,101,.77)
    b+=path('228b99','M0 118Q29 106 94 116T179 117Q221 112 256 114V144H0Z')+pen('9cddd9','M63 118h30m33 6h51m10 0h11m-39 12h29m-115-4h43',2.1)
    return b+foreground(v)



def space(v):
    b=''.join(dot(IVORY,41+(i*61)%226,5+(i*47)%118,1.65 if i%5==0 else 1) for i in range(32))
    star=path(IVORY,'M0-6L1-1 6 0 1 1 0 6-1 1-6 0-1-1Z')
    b+=group(star,131,22)+group(star,237,53)+group(star,91,76,.78)
    planet=dot('ffcd72',0,0,28)+path('f69759','M-27-7Q0-16 27-7L28 0Q5-9-28 0ZM-26 10Q0 3 26 10L20 19Q0 11-20 19Z')
    planet+=pen('ffefce','M-28-5C-72 4-18 18 35 6Q58 1 28-5',4)
    if v==1:
        return b+group(planet,176,66,1.48,-20)+dot('b2d9d8',81,66,15)+dot('ef986b',233,24,9)
    if v==2:
        satellite=pen(IVORY,'M-32 0H32',3)
        for x in (-58,20):
            satellite+=rect('8bc0e4',x,-12,38,24,3)+rect('2b5283',x+2,-10,34,20)+group(pen('8bc0e4','M2 0H36M12-10V10M24-10V10'),x,0)
        satellite+=rect(YELLOW,-14,-15,28,30,4)+rect(SALMON,6,-15,8,30)+path(IVORY,'M-18-32Q-16-13 5-15L6-19Z')+pen(IVORY,'M-8-24L0-35',3)
        return b+group(satellite,173,65,1.2,23)+dot('69cac2',93,263,167)+path('8aa85d','M0 144V132L58 100 80 106 119 101 173 120 160 128 217 144Z')
    b+=group(planet,115,41,.63,-17)
    if v==0:
        rocket=path('f67a59','M-12 10Q-28 18-24 39L-9 27H9L24 39Q28 18 12 10Z')+path(IVORY,'M0-50Q23-25 11 29H-11Q-23-25 0-50Z')+path(SALMON,'M0-50Q9-40 12-25H-12Q-9-40 0-50Z')
        rocket+=dot('188298',0,-8,10)+dot('1f3e62',0,-8,7)+dot('a5f7ff',2,-10,3)+path(YELLOW,'M-9 30Q-12 46 0 70Q12 46 9 30Z')+path('ffffff','M-4 30L0 55 4 30Z')
        return b+group(rocket,180,66,1.22,34)+mist(42,128,1.6,'91c4e0')+mist(72,144,2,'d5e4ea')
    b+=path('213451','M0 87L146 116 215 104 256 90V144H0Z')
    scope=rect(IVORY,-33,-10,79,20,3)+rect('ea7243',-41,-7,13,14,2)+rect('f39462',33,-14,16,28,3)+rect('a2b0ca',-30,5,64,5)
    return b+pen('e8ddd2','M146 124L170 72 196 124M171 77V125',5)+group(scope,170,68,1.16,-30)+dot(YELLOW,171,77,7)+foreground(v)


def hazards(v):
    if v==0:
        b=land(v)+path('61445e','M40 135L115 93 154 53 189 53 228 101 256 115V144H0Z')
        b+=path('fc704e','M91 111L154 53H189L227 99 192 74 220 122 175 68 161 111 160 72 126 103 144 73Z')
        b+=path('ffe680','M155 54L132 23 159 45 164 7 175 43 199 14 186 45 208 31 189 54 167 63Z')
        b+=''.join(dot(SALMON,x,y,r) for x,y,r in [(153,19,4),(135,37,3),(185,17,3),(219,39,5),(115,16,3),(205,22,2)])
        return b+path('293b4d','M0 83L135 135 256 107V144H0Z')+foreground(v)
    if v==2:
        b=land(v)+rect(IVORY,136,59,76,52)+path('bd5348','M120 65L173 25 226 65Z')+rect(TEAL,148,73,16,17)+rect(TEAL,179,73,16,17)
        for i,c in enumerate(('63c1c8','318dad','215678')):
            b+=path(c,f'M0 {91+i*19}q16-21 32 0'+'t32 0'*7+'V144H0Z')
        return b+cloud(101,49,.75,'899eae','435c78')
    if v==3:
        return land(v)+foothills(v)+cloud(179,51,1.09,'7491a6','3c5773')+''.join(
            path(c,f'M{110+i*7} {49+i*9}h{116-i*14}l{-17+(i%2)*24} 7h{-96+i*12}Z')
            for i,c in enumerate(('506e85','496984','324766','425778','324862','244561','234059','143546')))+foreground(v)
    return land(v)+pine(239,123,1.66,PINE)+pine(101,117,1,TEAL)+storm(v)+foreground(v)


def marker(x,y,s,c):
    pin=path(c,'M0 0Q-21-24-21-36a21 21 0 1 1 42 0Q21-24 0 0Z')
    return group(pin+dot(IVORY,0,-36,10),x,y,s)


def geography(v):
    b=land(v)+foothills(v)+birds(91,34,.8)
    sheet=path('fffada','M73 113L97 55 145 65 190 48 229 60 246 119 190 106 145 129Z')
    sheet+=path('badf96','M80 109L100 59 145 69V124Z')+path('81cda9','M145 69L190 52V102L145 124Z')+path('b3dd9b','M190 52L226 63 240 115 190 102Z')
    sheet+=pen('43b1c3','M100 65Q102 85 132 89T172 87Q200 77 213 90T239 101',8)+pen(IVORY,'M90 87L130 102 174 73 228 79M110 113L123 66M146 72L171 109M206 59L221 111',4)
    if v==0:
        b+=sheet+marker(178,86,1.26,SALMON)
    elif v==1:
        b+=sheet+pen('3f6460','M116 91q24-23 48 2t41-8',2.7)+marker(116,91,.9,TEAL)+marker(205,85,1.12,SALMON)
    elif v==2:
        b+=sheet+dot(TEAL,183,74,48)+dot(IVORY,183,74,42)
        dial=''.join(group(path('419691','M-2-35H2L0-26Z'),angle=i*30) for i in range(12))
        b+=group(dial+path(SALMON,'M-8 0L0-36 8 0Z')+path(TEAL,'M-8 0L0 36 8 0Z')+dot(PINE,0,0,4),183,74,1,25)
    else:
        b+=dot('2c91a3',163,72,57)+path('9dd277','M111 49L121 36 144 27 138 46 159 50 165 73 148 88 141 119 131 105 127 76 115 73ZM167 22L192 28 209 59 194 56 179 69 163 47ZM180 91L194 77 210 92 188 113Z')
        b+=marker(195,75,1.16,SALMON)+marker(132,55,.65,YELLOW)
    return b+foreground(v)


def transport(v):
    city=''.join(rect('74a3a0',x,53+(x%13)*2,15,50) for x in range(61,254,18))
    b=land(v)+city+rect('394d57',0,100,256,37)+pen('fff6c9','M85 122h30m11 0h24m36 0h20m11 0h34',2)
    if v in (0,1):
        bus=v==1
        b+=rect('f8bc40' if bus else 'fff8e6',89 if bus else 0,55 if bus else 61,135 if bus else 224,50 if bus else 44,10)
        b+=rect('2a535b',96 if bus else 0,65,121 if bus else 217,22,4)
        for x in range(13,190,19):
            if x>=96 or not bus:b+=rect('8fcdd1',x,68,15,16,2)
        b+=path('aedbdb','M186 68H213V84H186Z')+rect(SALMON,95 if bus else 0,92,129 if bus else 224,6)
        if not bus:
            b+=pen(TEAL,'M139 61L160 50 130 39H154M0 39H256',2)+path(IVORY,'M216 68Q239 89 238 100H215Z')
        for x in [112,202]:
            b+=dot('103746',x,104,10)+dot('a1c5ca',x,104,5)
    elif v==2:
        b+=path('ef7352','M89 110V85L119 81 138 57H186L205 81 229 89V110Z')+path(PINE,'M125 81L141 61H155V81ZM163 61H184L199 81H163Z')+rect(IVORY,214,91,12,6,2)
        for x in [119,202]:
            b+=dot(PINE,x,106,14)+dot('bbdbda',x,106,7)
    else:
        for x in (121,207):
            b+=dot(PINE,x,97,25)+dot('eaf6e3',x,97,21)
        b+=pen(SALMON,'M121 97L147 66 183 66 159 97H121M159 97L138 48M207 97L175 38',5)+pen(PINE,'M126 48h22m25-10h16',5)+dot(PINE,159,97,6)
    return b+foreground(v)


def travel(v):
    if v==0:
        plane=path('277b92','M-40 10L-64-15H-52L-27 0H70Q65 10 45 12H-40Z')+path('fffef1','M-58 0H61Q42-19 27-17H0L-39-45H-53L-27-15H-45Z')
        plane+=path('246779','M29-14H42L53-7H34Z')+path(SALMON,'M22-3L-27 37H-41L-15-3Z')+path(SALMON,'M-56 0L-72-30H-61L-31 0Z')
        plane+=''.join(dot(TEAL,x,-8,2) for x in range(-32,27,8))
        return land(v)+foothills(v)+mist(103,96,2)+group(plane,172,58,1.14,-17)+mist(225,117,1.64)+foreground(v)
    if v==1:
        b=land(v)+foothills(v)+pen(PINE,'M144 70V29H171V70',4)+rect('dd6847',117,50,78,73,8)+rect('f68e52',117,50,61,73,8)
        b+=pen(IVORY,'M130 53V120M165 53V120',6)+dot(TEAL,146,70,10)+path(IVORY,'M140 74L146 63 152 74Z')+dot(PINE,130,126,5)+dot(PINE,183,126,5)
        b+=group(rect('196d78',0,0,41,51,4)+dot(YELLOW,20,19,9)+rect(IVORY,8,34,25,3),179,81,1,-12)
        return b+foreground(v)
    if v==2:
        def balloon(x,y,s):
            return group(path('e66647','M-9 0C-88-91 88-91 9 0Z')+path(IVORY,'M-4 0C-46-91 46-91 4 0Z')+pen(PINE,'M-8 0L-5 10H5L8 0',1.5)+rect('754037',-6,9,12,10),x,y,s)
        return land(v)+foothills(v)+balloon(185,93,1.14)+balloon(104,82,.58)+birds(118,33,.9)+foreground(v)
    b=oceans(3)
    palm=path('614d3c','M-5 0Q8-39 0-76Q19-34 4 0Z')+path(TEAL,'M0-70Q-29-75-37-51Q-40-86-4-79Q-35-93-44-80Q-31-106 0-84Q15-112 36-95L9-81Q37-98 46-64Q23-83 7-75Q41-70 28-40Q24-64 0-70Z')
    return b+group(palm,240,144,1,-13)+path('f0ce8f','M83 144Q132 128 256 127V144Z')


ART={'weather':weather,'climate':climate,'environment':forest,'animals':animals,
     'farming':farming,'energy':energy,'oceans':oceans,'space':space,'hazards':hazards,
     'geography':geography,'transport':transport,'travel':travel}


def draw(key,variant,uid):
    v=variant%4
    top,base=[('f5fcfb','c3eeef'),('edf5ff','fee6c0'),('ffefe7','fdd199'),('c9ddf6','f4deea')][v]
    if key=='space':top,base=[('1c3369','5085b1'),('2f326b','755b9d'),('203967','548fa6'),('263464','e99588')][v]
    if key=='weather':top,base=[('f3fcff','9bd7e7'),('bbd2eb','eefaff'),('e0fcff','aad9dc'),('638abb','b0cde9')][v]
    if key=='hazards':top,base='9ca8c8','ffcfba' if v==0 else 'cbe2df'
    b=sky(uid,top,base)
    if key not in ('space','weather','hazards'):
        b+=dot(['ffbc4b','f9a65f','fff6ba','fff8e5'][v],[132,98,115,196][v],[48,47,52,34][v],[21,17,29,19][v])
        b+=mist(77+v*14,44-v*6,.9)+mist(210-v*8,20+v*7,.82)
    return b+ART[key](v)

