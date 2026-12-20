"""Illustrated civic districts. Geometry is authored on a 256 by 144 artboard."""
from html import escape


# Four different times of day. Colour roles run from sky to deep shadow.
_PALETTES = (
    'cfebee fff6ce ffc15a b1d6c9 71b4ad 2c8a84 1f6670 114853 419478 95c676 ffedbb d6a776 e3774c',
    'f8dce0 ffeac0 ff9e62 d7b7bb 9d9fb6 697da2 48577b 283859 45777c 94b388 fff0cc dca27b c95445',
    'c3e1fa faf3cb ffbd53 b7cfdd 76adcf 367fac 26577e 182f53 27897b 81b979 fdf6d7 e7b879 e25c48',
    'd7f1df fff0c3 ffab63 bad4b1 7fbca7 319886 176c66 103f43 448263 b4c95f fff1c6 d6985b ce633e',
)
_KEYS = ('government', 'law', 'housing', 'business', 'finance', 'economy', 'jobs',
         'population', 'health', 'education', 'science', 'commerce', 'industry', 'food')


def draw(key, variant, uid):
    """SVG content only. Public wrapper supplies the left feather and clipping."""
    if key not in _KEYS:
        raise ValueError(key)
    v = variant % 4
    k = _KEYS.index(key)
    sky, glow, sun, mist, far, blue, teal, ink, green, lime, wall, shade, brick = (
        '#' + c for c in _PALETTES[(k + v) % 4].split())
    white, ivory, yellow, orange = '#fff', '#fffaeb', '#ffd15c', '#ee8c37'
    grad = escape(str(uid), quote=True) + '-daylight'
    parts = [f'<defs><linearGradient id="{grad}" x1="0" y1="0" x2="0" y2="1">'
             f'<stop stop-color="white"/><stop offset=".39" stop-color="{sky}"/>'
             f'<stop offset="1" stop-color="{glow}"/></linearGradient></defs>']
    add = parts.append

    def p(c, d):
        add(f'<path fill="{c}" d="{d}"/>')

    def line(c, w, d):
        add(f'<path fill="none" stroke="{c}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round" d="{d}"/>')

    def r(c, x, y, w, h, radius=0):
        if radius:
            add(f'<rect fill="{c}" x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}"/>')
        else:
            p(c, f'M{x} {y}h{w}v{h}h-{w}Z')

    def dot(c, x, y, radius):
        add(f'<circle fill="{c}" cx="{x}" cy="{y}" r="{radius}"/>')

    def begin(x, y, scale=1, deg=0):
        add(f'<g transform="translate({x} {y}) scale({scale}) rotate({deg})">')

    def end():
        add('</g>')

    def tree(x, y, scale=1, c=None, tall=False):
        begin(x, y, scale)
        c = c or green
        if tall:
            p(c, 'M0-51C-4-47-14-5 0-5S4-47 0-51')
            p(ink, 'M1-46Q6-18 0-5Q11-7 1-46')
        else:
            p(c, 'M-2-36Q9-37 10-24Q18-10 4-7Q-13-4-13-17Q-13-23-9-26Q-8-35-2-36')
            p(green if c != green else teal, 'M0-7Q7-10 5-22L10-19 9-26Q19-8 0-7')
            line(ink, 1.2, 'M0-11-6-19M0-15l5-6')
        line(ink, 1.7, 'M0 0V-26')
        end()

    def windows(c, x, y, cols, rows, w=4, h=6, dx=8, dy=10):
        p(c, ''.join('M%d %dh%dv%dh-%dZ' % (x+a*dx, y+b*dy, w, h, w)
                     for a in range(cols) for b in range(rows)))

    def offices(x, y, h, w, face, flank, glass, mode):
        top = y-h
        r(face, x, top, w, h)
        p(flank, f'M{x+w} {top}l7 4v{h-4}h-7Z')
        if mode == 0:
            r(flank, x+2, top-4, w-6, 4)
            line(flank, 1.4, f'M{x+6} {top-4}v-8')
            windows(glass, x+3, top+4, (w-4)//5, (h-3)//7, 3, 4, 5, 7)
        if mode == 1:
            p(face, f'M{x} {top}l{w}-7v8h-{w}Z')
            p(flank, f'M{x+w} {top-7}l7 4v8h-7Z')
            windows(glass, x+3, top+2, (w-2)//4, 1, 1, h-3, 4)
            line(white, .8, f'M{x+2} {top+12}l{w-4}-13')
        if mode == 2:
            r(flank, x+1, top-3, w-1, 3)
            windows(glass, x+1, top+4, 1, (h-3)//6, w-3, 2, 1, 6)

    def foliage(c, x, y, size=1):
        begin(x, y, size)
        p(c, 'M-23 0Q-22-9-15-9C-13-16-7-15-4-14Q3-24 12-10Q21-11 23 0Z')
        end()

    def cloud(x, y, size):
        begin(x, y, size)
        p(white, 'M0 0q5-4 17-4 5-11 17-6 13-16 28 1 9 0 13 6 10 0 13 3Z')
        end()

    # Atmospheric depth. The main subject sits mostly to the right of x=110.
    r(f'url(#{grad})', 0, 0, 256, 96)
    dot(sun, (112,221,128,215)[v], (46,39,40,47)[v], (21,19,23,24)[v])
    cloud(42 + v*6, 30, .73)
    cloud(190 - v*12, 28 - v*2, .89)
    cloud(82 + v*38, 50 + v*2, .7)
    begin((215,108,220,118)[v], (36,38,40,42)[v], .9)
    line(teal, 1.55, 'M-9-6q6 0 8 4 2-5 8-6M4 4q4 0 5 3 1-4 6-5M-24 1q5 0 6 4 1-4 6-6')
    end()
    p(mist, ('M0 64Q60 42 113 61T216 59L256 52V102H0Z',
             'M0 79L80 52 104 62 152 43 187 64 221 58 256 72V102H0Z',
             'M0 35Q85 74 111 60T213 64L256 44V102H0Z',
             'M0 50L55 45 110 64 140 59 199 68 256 47V101H0Z')[v])
    if key in ('housing', 'science', 'food', 'education') or v == 1:
        p(far, 'M0 74Q46 51 108 73T200 75L256 63V105H0Z')
        p(green, 'M0 72Q82 68 129 87Q182 70 256 80V111H0Z')
    else:
        # A far skyline with chimneys, lift shafts and parapets.
        p(far, 'M0 97V73H45V65H67V76H75V60H84V55H89V60H95V71H106V66H120V78H138V61H149V69H163V72H186V50H198V62H204V76H224V57H230V53H237V57H241V73H245V61H256V100Z')
        p(blue, 'M0 100V83H68V79H92V74H116V84H130V76H154V80H211V73H216V68H229V79H245V74H256V102Z')
    r(lime, 0, 96, 256, 48)
    for x, size in ((58,.85),(75,1.19),(94,.76),(251,1.15),(237,.74)):
        tree(x + (v-1)*4, 99, size, green if x%2 else teal, (x+v)%2)
    foliage(teal,81,104,1.4)
    foliage(green,242,103,1.37)

    # Streets and riverfronts anchor the building silhouettes.
    if v == 0:
        p(green, 'M0 105Q176 113 256 96V144H0Z')
        p(wall, 'M161 102H191Q202 108 170 113T228 144H155Q93 124 152 112T161 102')
        p(lime, 'M0 101Q92 101 150 144H0Z')
        p(teal, 'M153 118Q188 113 256 105V144H215Q170 134 153 118')
        line(wall, 1.4, 'M116 109h9m-34 0h15M193 112h10')
    elif v == 1:
        r(teal,0,104,256,40)
        r(far,0,112,256,32)
        r(blue,0,118,256,26)
        p(mist, 'M165 110H227L202 116H218L203 121H218L182 126H211L189 129H214L201 134H228L209 144H164L155 138H190L169 133H181L171 129H145L178 123H169L180 119H154L177 113Z')
        line(ivory, 1.2, 'M80 116h36m12 0h5m-9 6h25m-32 8h31m21-11h25m24 3h16m-49 15h6m6-1h18M102 136h32')
        line(teal, 2, 'M66 107h77m62 9h29m-59 16h16m-87-8h16m21 11h19')
    elif v == 2:
        r(green, 0, 105, 256, 39)
        p(shade, 'M155 101H193L225 144H120Z')
        p(wall, 'M155 101H193L210 144H134Z')
        p(lime, 'M0 109Q104 117 146 144H0ZM209 144Q235 125 256 125V144Z')
        line(white, 1.8, 'M138 136h68m-63-9h58m-54-7h50m-46-6h44')
    else:
        r(wall, 0, 104, 256, 6)
        r(teal, 0, 110, 256, 24)
        line(wall, 1.6, 'M69 124h25m21 0h25m21 0h25m21 0h25')
        r(ink, 0, 131, 256, 13)

    def house(x,y,s,facade,roof):
        begin(x,y,s)
        p(shade, 'M12-51H37V-29H12Z')
        p(facade, 'M-19 0V-32L0-50 19-32V0Z')
        r(shade,19,-32,23,32)
        r(ink,26,-53,5,14)
        p(roof,'M0-51H26L45-30H18Z')
        line(ink,3,'M-21-30 0-51 20-30H44')
        dot(ink,0,-33,4)
        dot(wall,0,-33,2)
        windows(teal,-14,-23,3,1,6,8,11)
        windows(ink,23,-23,2,2,5,8,10,12)
        r(ink,-4,-12,8,12)
        windows(blue,-14,-11,2,1,6,7,22)
        p(ink,'M-20 0H44V-2H-20Z')
        end()

    def clock(x,y):
        dot(ink,x,y,6)
        dot(ivory,x,y,4.8)
        line(teal,1.25,f'M{x} {y-3}v3l3 1')

    def steps():
        p(shade,'M130 94H219V98H222V102H226V106H123V102H127V98H130Z')
        line(ivory,2,'M130 97h89m-92 4h95m-99 4h103')

    def temple():
        # Pale stone colonnade, carved triangular pediment and recessed entry.
        r(shade,131,60,87,39)
        r(ink,139,65,72,33)
        r(brick,166,73,17,24)
        line(yellow,1.3,'M174 74V98')
        windows(wall,134,65,6,1,6,31,15)
        windows(ivory,134,66,6,1,2,30,15)
        windows(white,132,65,6,2,10,3,15,28)
        p(teal,'M123 63 174 39 226 63Z')
        p(wall,'M129 63 174 43 219 63Z')
        p(shade,'M142 61 174 47 206 61Z')
        r(wall,124,62,101,4)
        line(ink,2,'M123 63H226')
        steps()

    def flag(x,y):
        line(ink,1.4,f'M{x} {y}v-15')
        p(brick,f'M{x+1} {y-15}q5-2 9 0t8-1v8q-5 2-9 0t-8 1Z')

    if key == 'government':
        # A cupola and two wings with an arcade.
        for x in (100,211):
            r(wall,x,68,37,35)
            r(brick,x-2,65,41,5)
            windows(teal,x+3,75,4,2,4,9,8,14)
        flag(174,30)
        r(shade,153,44,42,14)
        windows(teal,157,45,5,1,3,9,8)
        p(teal,'M150 44C150 18 198 18 198 44Z')
        p(blue,'M150 44Q152 25 174 25Q164 28 164 44Z')
        line(ink,2,'M148 44H200M171 26h6')
        temple()
        clock(174,55)
    elif key=='law':
        # Scales of justice in bronze.
        p(ink,'M164 90H184L196 96H152ZM170 91V39H178V91Z')
        r(orange,171,37,3,53)
        line(ink,4,'M133 45Q161 46 174 37Q190 46 215 45')
        line(yellow,1.8,'M133 43Q161 44 174 35Q190 44 215 43')
        dot(ink,174,36,7)
        dot(yellow,174,35,4)
        for x in (135,213):
            begin(x,45)
            line(ink,1.8,'M-17 26 0 0 17 26M0 0V26')
            dot(orange,0,0,3.2)
            p(ink,'M-20 25H20Q13 46-12 37Q-17 34-20 25')
            p(orange,'M-19 26H17Q9 42-11 35Z')
            r(yellow,-21,24,42,4,2)
            end()
        r(teal,143,96,62,5)
        r(ink,138,100,72,5)
    elif key=='housing':
        house(112,96,.8,ivory,teal)
        house(213,99,.9,yellow,teal)
        tree(144,101,1.24,green,True)
        house(168,102,1.32,wall,brick)
        line(white,1.5,'M105 98h53m-53 4h53m31-4h56m-56 4h56')
        windows(ivory,105,95,7,1,2,10,8)
        windows(ivory,193,95,7,1,2,10,8)
    elif key in ('business','jobs','economy','population'):
        offsets=(0,8,-4,4)
        ts={'business':(39,64,76,49,39),'jobs':(56,41,34,48,60),
            'economy':(34,36,43,51,76),'population':(38,51,34,37,52)}[key]
        for j,(x,h) in enumerate(zip((100,128,157,186,212),ts)):
            offices(x+offsets[v],101,h+offsets[(v+j)%4]//2,24,
                    (wall,teal,blue,wall,brick)[j],(shade,ink,teal,brick,teal)[j],
                    (blue,mist,ivory,teal,wall)[j],(j+v)%3)
        if key=='business':
            r(ink,109,89,107,15)
            windows(sky,112,92,13,1,6,8,8)
            r(white,107,86,111,3)
            line(ink,1.5,'M169 27V12')
        if key=='economy':
            for j,h in enumerate((15,28,45,62)):
                x=132+22*j
                r(ink,x,103-h,17,h)
                r((brick,orange,yellow,wall)[j],x,103-h,14,h)
                r(ivory,x,103-h,14,2)
            line(white,8,'M108 71 135 50 155 56 203 18M184 18H203V35')
            line(ink,4.3,'M108 71 135 50 155 56 203 18M184 18H203V35')
        if key=='jobs':
            r(ink,153,38,39,20,6)
            r(wall,157,42,31,16,3)
            r(blue,160,45,25,12,2)
            r(ink,124,52,102,52,7)
            r(brick,124,51,94,49,6)
            p(orange,'M124 58Q124 51 131 51H211Q218 51 218 58V72L171 82 124 72Z')
            p(ink,'M124 72 171 80 218 72V75L171 85 124 75Z')
            windows(ink,141,52,2,1,6,48,54)
            windows(yellow,140,72,2,1,8,8,54)
            r(ink,165,75,13,12,2)
            r(yellow,166,75,11,9,2)
            dot(ink,171,79,1.7)
        if key=='population':
            # Small groups, including a child, in front of the residential skyline.
            def person(x,y,s,hair,skin,shirt,style):
                begin(x,y,s)
                if style==1: r(hair,-13,-52,26,31,10)
                p(shirt,'M-20 0Q-20-24 0-24Q20-24 20 0Z')
                r(skin,-4,-32,8,13,3)
                dot(skin,0,-37,10)
                p(hair,('M-10-34Q-15-54 4-49Q14-48 10-34L6-42Q-3-37-9-38Z',
                        'M-11-36Q-11-53 1-50Q13-50 11-37Q5-38 0-44Q-3-38-11-36Z',
                        'M-10-34Q-17-37-13-42Q-15-48-9-49Q-6-55 0-52Q8-55 10-48Q19-44 10-35L8-41Q0-39-8-42Z')[style])
                if style==1: dot(hair,5,-50,6)
                line(ivory,1.8,'M-7-22Q0-13 7-22')
                end()
            person(114,101,.9,ink,'#ac6852',blue,2)
            person(225,101,.9,ink,'#f8b87f',brick,1)
            person(149,104,1.25,ink,'#e88c59',yellow,0)
            person(193,104,1.16,ink,'#9d5542',ivory,1)
            person(173,104,.78,ink,'#c57347',teal,2)
    elif key=='finance':
        temple()
        dot(orange,174,55,6)
        dot(yellow,174,54,4.5)
        for x,h in ((102,4),(119,6),(215,3)):
            for j in range(h):
                r('#ba562b',x,99-5*j,24,6,2)
                r(orange,x,99-5*j,18,5,2)
                r(yellow,x,98-5*j,23,2,1)
        for x,y in ((213,87),(131,91)):
            dot(ink,x,y+1,17)
            dot(yellow,x,y,17)
            dot(orange,x,y,13)
            p(yellow,f'M{x} {y-9}l6 9-6 9-6-9Z')
            line(ivory,1.8,f'M{x-13} {y-5}q3-8 10-9')
    elif key in ('health','education'):
        school=key=='education'
        r(brick if school else ivory,114,62,121,39)
        r(ink,112,60,125,5)
        windows(wall if school else blue,120,70,11,2,8,10,10,16)
        if school:
            flag(174,38)
            p(teal,'M100 62 120 49H226L244 62Z')
            p(wall,'M149 102V52L174 33 199 52V102Z')
            line(ink,4,'M145 54 174 31 203 54')
            clock(174,52)
            windows(teal,155,64,4,1,6,12,11)
        else:
            r(mist,155,34,56,67)
            r(white,148,34,54,67)
            r(teal,145,31,62,5)
            windows(blue,152,63,5,2,6,6,10,9)
            # The green medical sign.
            p('#098d76','M171 40H179V47H186V55H179V62H171V55H164V47H171Z')
        r(ink,158,83,32,20)
        r(teal,161,85,26,18)
        line(ivory,1.7,'M174 85V102M163 93h22')
        r(brick,152,80,44,5)
        line(wall,2,'M147 103h54')
    elif key=='science':
        # Flask, beaker and a sliver of contrasting glass on a dark worktop.
        r(ink,99,100,139,6,2)
        begin(155,23)
        p(ivory,'M-11 0H11V27L38 66Q45 78 29 78H-29Q-45 78-38 66L-11 27Z')
        line(ink,3,'M-11 0H11V27L38 66Q45 78 29 78H-29Q-45 78-38 66L-11 27ZM-15 0H15')
        p(blue,'M-17 43Q-8 39 0 42T17 43L34 68Q38 74 29 74H-29Q-37 74-34 68Z')
        p(teal,'M-27 59Q-17 54 0 59T27 59L34 68Q38 74 29 74H-29Q-37 74-34 68Z')
        line(white,3,'M-26 62-15 45')
        line(ink,1.7,'M2 10h8m-4 7h4m-8 7h8')
        for x,y,sz in ((0,47,3),(-9,61,3),(12,56,4),(-3,30,3),(11,66,2),(-1,15,2)):
            dot(sky,x,y,sz)
        end()
        p(ivory,'M190 48H232L227 55V96Q227 101 222 101H201Q194 101 194 96V55Z')
        line(ink,3,'M190 48H232L227 55V96Q227 101 222 101H201Q194 101 194 96V55Z')
        p(orange,'M198 71Q204 67 212 71T223 70V97H198Z')
        windows(ink,215,58,1,5,9,2,8,8)
        dot(wall,207,79,3)
        dot(wall,204,88,2)
        for x,y,sz in ((196,33,4),(114,46,5),(180,18,3)):
            dot(white,x,y,sz+1.5)
            dot(far,x,y,sz)
    elif key=='industry':
        for x,h in ((136,57),(153,73),(216,63)):
            p(shade,f'M{x} 98l3-{h}h9l3 {h}Z')
            windows(brick,x+2,98-h,1,3,11,6,8,12)
            line(ink,2,f'M{x+1} {98-h}h13')
        p(teal,'M98 103V76L138 56V76L182 56V76L226 56V103Z')
        line(ink,3,'M98 76 138 56V76L182 56V76L226 56V103')
        windows(yellow,106,78,11,1,7,9,11)
        windows(ink,106,91,11,1,7,11,11)
        for x,c in ((104,orange),(147,brick),(201,blue)):
            r(c,x,92,33,14,1)
            windows(wall,x+4,94,6,1,1,10,5)
    elif key in ('commerce','food'):
        fruit=key=='food'
        canopy=green if fruit else brick
        r(ink,121,45,107,59)
        if not fruit:
            r(shade,121,31,107,72)
            r(wall,121,31,97,72)
            r(ink,117,28,114,5)
            windows(teal,127,38,9,1,6,10,10)
            r(teal,128,66,84,37)
            r(sky,132,70,46,23)
            line(white,2,'M135 84l9-12m18 17 12-15m-7 17 7-9M185 66V102')
            r(wall,131,94,48,8)
            r(far,191,70,16,25)
            dot(yellow,193,87,1.6)
        else:
            r(wall,125,67,99,23)
            r(shade,121,85,108,19)
            windows(brick,122,90,1,2,104,2,8,7)
        for a in range(8):
            x=110+a*16
            c=(canopy,ivory)[a%2]
            p(c, f'M{126+12*a} 51h12L{x+16} 63v3a8 8 0 0 1-16 0v-3Z')
            p((teal if fruit else '#b84e42', wall)[a%2],f'M{x} 64h16v2a8 8 0 0 1-16 0Z')
        if fruit:
            for x,c in ((121,brick),(157,orange),(194,green)):
                for j in range(3):
                    dot(c,x+7+j*10,82,6)
                    p(ink, f'M{x+7+j*10} 77q0-6 6-6 0 4-6 6')
                    dot(yellow,x+5+j*10,80,1.6)
                p(shade,f'M{x} 84h35l-3 17h-29Z')
                windows(wall,x+3,87,1,3,29,2,8,5)
            begin(174,45)
            p(green,'M0-8Q-14-20 0-26Q4-18 0-8Q4-23 18-22Q13-8 0-8')
            p(brick,'M0-8C-20-20-25 5-10 13Q0 11 8 13C25 4 18-19 0-8Z')
            line(yellow,3,'M-12 2q0-5 4-6')
            end()
    if key in ('health','government','housing','education','business','commerce'):
        tree(110,104,.9,green,v%2)
        tree(239,104,1.25,teal,True)
        foliage(green,222,105,.85)
        foliage(lime,118,106,.7)
    if v==3:
        # Passing car.
        begin((139,194)[k%2],125)
        p(yellow,'M-22 0V-7L-15-9-8-16H6L13-9 21-6V0Z')
        p(ink,'M-12-9-7-14H-2V-9ZM0-9V-14H5L10-9Z')
        r(orange,-22,-3,43,3)
        for x in (-13,12):
            dot(ink,x,0,4)
            dot(wall,x,0,1.8)
        r(white,16,-6,5,3)
        end()
    # Side foliage frames the ground plane without interfering with the subject.
    for x,y,c,sc in ((60,129,green,1.8),(82,141,teal,1.7),(105,145,ink,1.15),
                       (258,139,green,2.1),(251,147,ink,1.9)):
        foliage(c,x,y,sc)
    p(ink,'M0 109Q86 112 121 144H0ZM194 144Q239 139 256 113V144Z')
    p(lime,'M83 144Q68 132 65 120Q78 125 82 135Q81 121 89 118Q91 131 87 135Q96 124 103 126L88 144ZM221 144Q211 137 211 125Q221 127 223 139Q222 124 235 117Q235 132 226 138L241 130 229 144Z')
    line(wall,1.2,'M110 144q-5-13-10-16m9 15q1-12 9-15m122 15q0-13 11-25')
    for x,y in ((100,128),(118,128),(251,118)):
        dot((yellow,brick,ivory)[(x+k)%3],x,y,2.6)
    return ''.join(parts)
