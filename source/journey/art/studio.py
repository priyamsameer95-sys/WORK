"""Hand-drawn studio scenes for the index cards, 256 by 144 user units."""

from math import cos, pi, sin

# Sky, horizon, hazy ridge, distant hillside, shade, ink, work surface,
# sunlit edge and two local accents. Four times of day per subject.
_PALETTES = (
    'bddfef fbf3d2 b5d8cd 74b7a4 2d817c 123e49 8bcfc0 f6ce77 eb7651 51cbb0',
    'ffd4c2 fff5c9 e8ae97 bb8091 765c80 323957 e8aa81 ffda6d e86f60 56c6b1',
    '9699dc ffc3c0 b293c3 766fad 475287 212f55 778ec7 fff2b3 ff9883 7cdbd8',
    'c6e6d4 ffe6b0 d3ce91 99b070 407f68 114c4c e1b978 ffc054 e66544 55c49c',
)
IVORY, WHITE, GOLD, RUBY = '#fff6db', '#fffcf4', '#ffbe49', '#df6042'


def shape(color, d):
    return f'<path fill="{color}" d="{d}"/>'


def line(color, width, d):
    return f'<path fill="none" stroke="{color}" stroke-width="{width}" d="{d}"/>'


def box(color, x, y, w, h, r=0):
    corners = f' rx="{r}"' if r else ''
    return f'<rect fill="{color}" x="{x}" y="{y}" width="{w}" height="{h}"{corners}/>'


def dot(color, x, y, r):
    return f'<circle fill="{color}" cx="{x}" cy="{y}" r="{r}"/>'


def group(transform, content):
    return f'<g transform="{transform}">{content}</g>'


def star(color, x, y, r):
    return shape(color, f'M{x} {y-r}q0 {r} {r} {r}q-{r} 0-{r} {r}q0-{r}-{r}-{r}q{r} 0 {r}-{r}Z')


def scene(v, uid, theme):
    sky, horizon, hazy, hill, shade, ink, desk, sun, coral, mint = theme
    sky_id = f'{uid}studio'
    upper = (
        f'<defs><linearGradient id="{sky_id}" x2="0" y2="1">'
        f'<stop stop-color="#fff"/><stop offset=".32" stop-color="{sky}"/>'
        f'<stop offset=".74" stop-color="{horizon}"/></linearGradient></defs>'
        + box('url(#' + sky_id + ')', 0, 0, 256, 144)
    )
    x, y, r = [(105, 49, 19), (216, 38, 24), (119, 33, 16), (189, 40, 24)][v]
    upper += dot(sun, x, y, r)
    if v == 2:
        upper += dot(sky, 126, 27, 15)
        upper += ''.join(star(IVORY, *xy) for xy in ((80, 53, 4), (160, 21, 3), (236, 40, 6), (214, 28, 3)))
    else:
        upper += group(f'translate({v * 4} {v * 2})', shape(WHITE, 'M60 40q5-5 15-5 6-10 15-2 8 0 13 7Zm72-15q6-5 11-4 10-13 20-1 9 0 16 5ZM202 47q6-4 12-4 10-11 18-1 10 0 16 5Z'))
    if v in (0, 3):
        hills = (
            shape(hazy, 'M0 88L74 50 96 68 135 44 167 69 216 46 235 56 256 38V112H0Z')
            + shape(hill, 'M0 96Q57 51 102 72T192 82Q233 61 256 61V112H0Z')
            + shape(shade, 'M0 94Q88 80 134 89T256 73V112H0Z')
        )
        if v == 0:
            hills += box(desk, 0, 93, 256, 19) + line(IVORY, 1, 'M70 99h22m5 0h5m122-2h16m-9 5h19M72 106h43')
        else:
            hills += shape(hazy, 'M0 110Q142 78 256 100V113H0Z') + line(IVORY, 1, 'M38 103L130 93M97 103L139 94M211 98L256 106')
        hills += line(shade, 1.5, 'M220 28q4 0 6 4 2-5 7-6M206 23q3 0 4 3 1-3 5-4')
    else:
        hills = shape(hazy, 'M0 108V70H64V56H76V65H91V48H109V79H197V58H213V72H222V50H237V65H246V54H256V109Z')
        hills += shape(hill, 'M0 108V85H64V63H83V81H98V72H119V98H203V71H214V78H227V62H242V89H248V78H256V111Z')
        hills += line(sun, 2, 'M69 71h3m4 0h2M69 78h3m4 0h2M102 80h4m4 0h3M231 68h2m4 0h1m-7 7h2m4 0h1m-7 8h2m4 0h1')
        hills += shape(shade, 'M0 109V95L57 88 87 96 100 92 173 103 224 88 256 95V109Z')
    ground = (
        box(desk, 0, 109, 256, 35)
        + line(IVORY, 1.2, 'M55 114h34m-2 13h37m-9 9h33m9 0h8m43-9h24M44 111h208')
        + f'<ellipse cx="165" cy="117" rx="70" ry="7" fill="{ink}" opacity=".22"/>'
    )
    return upper + hills + ground


def leaves(v, theme):
    _, _, _, hill, shade, ink, _, sun, coral, mint = theme
    # Overscan the corners to anchor each scene and carry the eye inward.
    tuft = (
        shape(shade, 'M0 0L-26-3Q-56-15-59-33Q-30-35-23-15Q-39-43-27-62Q-7-54-8-25Q-8-72 15-75Q28-42 8-32Q40-56 55-32Q30-6 0 0Z')
        + line(hill, 1.2, 'M-50-28L-21-6M-26-49Q-12-28-14-10')
        + shape(ink, 'M0 0H-48Q-41-9-21-6Q-48-16-43-24Q-19-25-8-7Q-17-39 1-47Q13-36 5-15Q24-39 47-31Q45-22 30-17Q60-22 74 0Z')
        + shape(mint, 'M-48 0Q-56-4-60-15Q-49-14-44-4L-44-15L-36 0Z')
    )
    if v % 2:
        tuft += dot(coral, -13, -18, 4) + dot(sun, -6, -24, 4) + dot(coral, -4, -13, 4)
    return (group(f'translate(259 145) scale({[.79,.6,.73,.92][v]})', tuft)
            + group(f'translate({[58,49,51,42][v]} 145) scale(-.9 .72)', tuft))


def compose(key, v, t):
    _, _, haze, hill, shade, ink, desk, sun, coral, mint = t
    if key == 'code':
        # Open notebook, terminal, angled keys, and a ceramic cup.
        laptop = (
            box(ink, 110, 39, 105, 68, 6) + box(shade, 115, 44, 95, 57, 3)
            + box(ink, 115, 53, 95, 48)
            + ''.join(dot(c, 121+i*6, 48.5, 1.5) for i,c in enumerate((coral, GOLD, mint)))
            + line(mint, 3, 'M123 63h14m6 0h9M125 83h12m-8 7h25M184 63h14M190 71h8')
            + line(sun, 3, 'M123 70h11m-3 7h8M188 90h8')
            + line(WHITE, 3.2, 'M157 69l-8 7 8 6m21-13 8 7-8 6')
            + line(coral, 3.5, 'M170 63l-7 25')
            + shape(IVORY, 'M110 106H215L226 116H99Z')
            + shape(ink, 'M99 116H226Q225 121 220 121H105Q99 120 99 116')
            + line(shade, 1.6, 'M114 109h97M111 112h37m28 0h38')
        )
        mug = (line(ink, 3, 'M11 3q10-1 8 6-1 4-7 4')
               + box(coral, -2, 0, 16, 17, 3) + line(IVORY, 1.5, 'M1 3v9M4-4q4-2 0-6t0-6M10-5q-3-3 0-7'))
        if v % 2:
            laptop += (box(ink, 117, 56, 91, 42)
                       + line(WHITE,3.2,'M128 65l8 6-8 6m12 0h8')
                       + line(mint,2.4,'M127 88h15m6 0h22m5 0h5M158 66h27m5 0h6')
                       + line(coral,2.4,'M158 73h10m6 0h20M183 88h9'))
        return laptop + group(('translate(85 100) scale(-1 1)' if v%2 else 'translate(219 101)'), mug)

    if key == 'security':
        circuits = line(shade, 2, 'M88 56h19l17 18h86l14-18h15M83 91h26l14-11h87l14 11h20M120 34l16 22h67l14-23')
        circuits += ''.join(dot(ink, x, y, 4)+dot(mint,x,y,2) for x,y in ((88,56),(83,91),(120,34),(239,56),(244,91),(217,33)))
        shield = (
            shape(ink, 'M166 22Q186 37 206 37Q213 101 166 121Q119 101 126 37Q146 37 166 22Z')
            + shape(mint, 'M166 30Q183 41 201 42Q205 96 166 114Q127 96 131 42Q149 41 166 30Z')
            + shape(shade, 'M166 30Q183 41 201 42Q205 96 166 114Z')
            + line(IVORY, 1.6, 'M137 48Q151 47 162 40M137 55v7')
        )
        lock = (line(ink,6,'M153 70V61a13 13 0 0 1 26 0v9') + line(IVORY,3,'M153 70V61a13 13 0 0 1 26 0v9')
                + box(ink,146,66,40,29,5) + box(GOLD,147,64,38,28,5) + dot(ink,166,76,4) + line(ink,4,'M166 78v6'))
        check = line(ink, 10,'M147 74l13 13 24-29') + line(sun, 7,'M147 72l13 13 24-29')
        return circuits + shield + (lock if v%2==0 else check)

    if key == 'ai':
        bot = (
            line(ink, 3, 'M165 50V28M115 68h98M144 110q-35 0-39-24m84 24q34-1 38-24')
            + dot(coral,165,27,6) + dot(IVORY,164,25,2)
            + box(ink,132,92,66,26,9) + box(mint,137,98,56,20,7) + dot(ink,165,109,6) + dot(sun,165,109,3)
            + box(shade,111,57,108,25,6) + box(ink,119,40,92,59,19)
            + box(IVORY,122,40,86,55,17) + box(ink,130,49,70,38,15)
            + (line(mint,4,'M143 66q6-11 12 0M175 66q6-11 12 0') if v%2 else box(mint,146,57,6,13,3)+box(mint,178,57,6,13,3))
            + line(sun,2.5,'M160 74q5 6 10 0') + dot(coral,142,73,2.5) + dot(coral,188,73,2.5)
            + dot(ink,105,86,7) + dot(ink,227,86,7) + dot(coral,105,85,5) + dot(coral,227,85,5)
            + star(WHITE,92,45,9) + star(WHITE,224,38,7)
        )
        return group('rotate(' + str((-3,4,0,2)[v]) + ' 165 115)', bot)

    if key == 'communications':
        envelope = (
            box(ink,113,62,102,55,5)
            + shape(shade, 'M113 64l48-37q4-3 8 0l46 37-51 47Z')
            + group('rotate(-6 160 85)', box(IVORY,127,42,75,58,3)
                    + box(coral,134,50,15,13,1) + line(shade,2,'M158 52h33M158 59h22M134 71h57M134 78h38'))
            + shape(mint,'M113 63l51 34 51-34v49q0 4-5 4h-92q-5 0-5-4Z')
            + shape(shade,'M113 113l46-29q5-4 10 0l46 29-2 3h-98Z')
            + shape(haze,'M113 115l46-27q5-4 10 0l46 27Z')
            + dot(coral,164,92,10) + line(IVORY,2,'M160 92l3 3 6-7')
        )
        plane = shape(WHITE,'M0 12L41 0 26 26 16 18 10 24 9 16Z') + shape(hill,'M9 16L41 0 15 17 10 24Z')
        return envelope + group(('translate(113 32) scale(-.93 .93)' if v%2 else 'translate(203 24)'),plane)

    if key == 'culture':
        canvas = (box(ink,119,34,90,68,2) + box(GOLD,121,35,86,65,2) + box(IVORY,124,38,80,59,1)
                  + box(haze,128,42,72,51) + dot(sun, (144,182,146,168)[v],56,10)
                  + shape(shade,'M128 82l24-23 20 19 12-9 16 12v12h-72Z')
                  + shape(IVORY,'M144 67l8-8 9 9-6-2-4 3-3-4Z')
                  + shape(mint,'M128 79Q164 96 200 77V93H128Z') + line(WHITE,1,'M155 88h24m-8 3h8'))
        easel = line(ink,6,'M164 25v78M145 89l-12 31M183 89l12 31M115 102h98')
        brushes = (line(ink,2,'M224 104l-5-28m8 27 8-30m-11 25 1-30')
                   + shape(coral,'M219 79q-6-2-5-11 8 5 5 11M225 70q-6-4 1-11 4 9-1 11')
                   + box(ink,216,95,21,21,3) + box(mint,216,95,21,5,1))
        return easel + canvas + brushes + star(WHITE,102,54,6)

    if key == 'games':
        gamepad = (
            shape(ink,'M153 49H179Q204 35 215 71L225 103C229 127 206 129 185 101H146C125 129 102 127 106 103L116 71Q127 35 153 49Z')
            + shape(IVORY,'M152 52H180Q203 39 212 71L221 104Q223 129 186 96H145Q108 129 110 104L119 71Q128 39 152 52Z')
            + dot(haze,137,70,17) + line(ink,7,'M127 70h20m-10-10v20')
            + dot(coral,201,69,5)+dot(GOLD,191,59,5)+dot(shade,181,69,5)+dot(mint,191,79,5)
            + box(ink,158,58,14,4,2)+dot(ink,153,87,8)+dot(ink,176,87,8)+dot(shade,153,86,5)+dot(shade,176,86,5)
        )
        tilt = [-5,5,-2,2][v]
        return (line(ink,3.5,'M164 54C164 23 125 20 112 36S68 46 62 31')
                + group(f'rotate({tilt} 165 83)',gamepad) + star(coral,218,32,10)+star(WHITE,101,67,7)+star(sun,190,25,6))

    if key == 'sports':
        # Grandstand and pitch under floodlights, with a match ball in front.
        stands = (shape(ink,'M0 81Q94 44 256 72V111H0Z')
                  + shape(shade,'M0 90Q94 53 256 81V108H0Z')
                  + line(IVORY,1.3,'M33 80Q124 55 256 76M0 94Q95 55 256 84'))
        stands += ''.join(dot((coral,sun,WHITE,mint)[(i*i+3*i+j*3+i*j)%4], 60+i*7+j%2*3, 71+j*5+round((i-10)**2*.046), 1.7)
                          for i in range(27) for j in (0,1))
        stands += line(ink,2.5,'M102 65V35M233 71V38')
        for x,y in ((102,35),(233,38)):
            stands += group(f'translate({x} {y})',box(ink,-14,-4,28,12,2) + line(IVORY,2.7,'M-10 0h2m4 0h2m4 0h2m4 0h2M-10 4h2m4 0h2m4 0h2m4 0h2'))
        pitch = (shape('#498d68','M0 88Q91 78 256 95V144H0Z') + shape('#82b96a','M0 95Q90 85 256 99V144H0Z')
                 + line(IVORY,1.7,'M0 130L170 102 256 107M105 144l65-42M98 105V82h36v20M98 82l-10 7v17M134 82l-10 7H88M88 106h37V89')
                 + f'<ellipse fill="{shade}" cx="183" cy="128" rx="42" ry="6"/>')
        if v%2:
            ball = dot(ink,182,92,38)+dot('#f9934d',182,92,35)+line(ink,2.5,'M148 82Q170 107 217 96M167 126Q192 99 189 57M155 68Q194 72 203 121M151 109Q188 96 209 70')
        else:
            ball = (dot(ink,182,92,38)+dot(IVORY,182,92,36)
                    + shape(ink,'M182 77l15 11-6 18h-18l-6-18Z M145 88l10-16 3 12-7 12ZM176 55h12l4 9-10 5-10-5ZM219 88l-10-16-3 12 7 12ZM158 119l4-9 10 6v11ZM206 119l-4-9-10 6v11Z')
                    + line(ink,1.8,'M182 65v17M154 83l17 6m22 0 17-6M175 101l-9 15m23-15 9 15'))
        return stands+pitch+ball

    if key == 'music':
        disc = dot(ink,160,75,46)
        for r in (25,29,32,37,40,43):
            disc += f'<circle cx="160" cy="75" r="{r}" stroke="{shade}" stroke-width="1" fill="none"/>'
        disc += (f'<path fill="{mint}" opacity=".35" d="M160 75l-38-20q9-15 20-19ZM160 75l38 20q-9 15-20 19Z"/>'
                 + dot(coral,160,75,18)+dot(sun,160,75,12)+dot(ink,160,75,4))
        if v%2:
            deck = (box(ink,104,35,124,85,5)+box(hill,105,32,124,84,5)+box(IVORY,108,35,118,78,4))
            arm = (dot(ink,213,50,9)+dot(shade,213,49,5)+line(ink,5,'M213 50v35l-18 9')
                   + line(WHITE,1.6,'M212 50v35l-18 8')+line(coral,7,'M200 91l-8 5')+dot(ink,216,104,5))
            return deck + group('translate(16 7) scale(.89)',disc) + arm
        sleeve = group('rotate(-7 175 112)',box(ink,123,37,87,82,2)+box(coral,125,37,85,79,2)
                       + shape(sun,'M125 37l77 79h-76Z'))
        notes = (line(ink,2.5,'M91 78V55l15-4v21M224 55V38l13-4v17')
                 + dot(ink,88,78,4.5)+dot(ink,103,72,4.5)+dot(ink,221,55,4.5)+dot(ink,234,51,4.5))
        return sleeve + group('translate(15 0)',disc) + notes

    if key == 'film':
        reel = dot(ink,197,75,45)+dot(haze,197,75,42)+dot(IVORY,197,75,39)
        for i in range(5):
            a = 2*pi*i/5
            reel += dot(shade,round(197+24*sin(a)),round(75-24*cos(a)),10)
        reel += dot(ink,197,75,6)+dot(sun,197,75,3)
        marks = shape(IVORY, ''.join(f'M{x} 0h9l-7 12h-9Z' for x in (12,31,50,69)))
        board = (box(ink,98,65,82,55,3) + group('translate(98 65)',marks)
                 + group(f'translate(98 63) rotate({(-20,-8,-24,-13)[v]})',box(ink,0,-12,82,12,1)+group('translate(0 -12)',marks))
                 + dot(coral,102,70,2.5)+line(IVORY,1.4,'M102 82h74M103 101h72M125 85v13m27-13v13M103 111h50m7 0h14')
                 + line(sun,3,'M107 92h12m11 0h15m13 0h13'))
        return reel+board+star(WHITE,94,44,9)+star(WHITE,218,22,6)

    if key == 'books':
        def volume(x, y, w, col, direction):
            content = (box(ink,0,1,w,17,3)+box(col,0,0,w,16,3)+box(IVORY,6,3,w-6,10,3)
                       + line(haze,1,'M12 7h34m4 0h8M23 10h31'))
            return group(f'translate({x+(w if direction<0 else 0)} {y}) scale({direction} 1)',content)
        stack = (volume(115,101,100,shade,1) + volume(110,83,94,coral,-1)+volume(119,65,88,sun,1))
        if v%2:
            top = (volume(125,47,85,ink,-1)+shape(coral,'M165 54h10v21l-5-5-5 5Z') +
                   group('translate(99 43) rotate(-6)',box(ink,0,0,14,76,3)+box(mint,1,0,11,76,2)+box(GOLD,1,10,11,5)+box(GOLD,1,62,11,3)))
        else:
            top = (shape(ink,'M111 34Q143 34 164 47Q180 33 219 34L209 64Q180 58 164 68Q140 57 119 64Z')
                   + shape(IVORY,'M116 29Q140 27 164 43Q185 28 214 28L207 60Q179 55 164 65Q144 55 121 60Z')
                   + line(hill,1.5,'M164 43v21M125 39q16 0 31 9M126 45q15 0 30 9M172 46q13-7 34-8M172 52q13-8 31-8')
                   + shape(coral,'M183 36l8-3v29l-4-4-4 5Z'))
        return stack+top+shape(coral,'M137 108h12v21l-6-5-6 5Z')+star(WHITE,228,54,9)

    if key == 'news':
        paper = (box(ink,118,34,97,86,3) + box(IVORY,116,31,97,86,3) + box(ink,123,38,83,13,1)
                 + line(mint,2,'M128 43h16m4 0h40m4 0h8M128 47h22m5 0h16m4 0h24')
                 + line(ink,1.5,'M123 55h82M123 93h82M123 107h82')
                 + box(haze,123,59,41,29) + dot(sun,153,67,6)
                 + shape(shade,'M123 88V73l13-5 16 8 12-4v16Z')
                 + shape(mint,'M123 88V81l21-5 20 9v3Z')
                 + line(ink,2,'M171 62h32M171 67h23M171 72h32M171 77h32M171 82h26M171 87h32M124 98h39m7 0h28M124 102h33m13 0h33')
                 + shape(coral,'M108 42H116V109H104L95 50Z')+line(ink,2,'M106 51l5 47'))
        roll = (box(shade,100,110,123,12,6) + box(mint,100,109,123,8,4)
                + dot(ink,219,115,7) + dot(IVORY,219,115,4) + dot(shade,219,115,2))
        if v % 2:
            paper += box(ink,123,59,41,29) + shape(mint,'M127 88V78h6v10Zm10 0V69h6v19Zm10 0V74h6v14Zm10 0V63h5v25Z')
        return group(f'rotate({(-4,4,-7,0)[v]} 160 108)',paper)+roll

    if key == 'photos':
        body = (line(ink,3,'M113 69q-28-17-26 9t26 21M215 73q26-14 22 13t-23 22')
                + box(ink,120,47,17,9,2)+shape(ink,'M146 56l8-17h26l9 17Z')
                + box(IVORY,156,43,21,7,1)+box(ink,109,53,115,62,8)+box(IVORY,110,53,113,55,7)
                + box(shade if v%2 else coral,109,68,115,39,4)+box(ink,113,69,18,38,3)
                + box(ink,194,57,21,8,2) + box(GOLD,196,59,17,4,1)+dot(ink,122,60,4))
        lens = (dot(ink,168,84,37)+dot(IVORY,168,84,33)+dot(shade,168,84,31)+dot(ink,168,84,26)
                + dot(hill,168,84,19)+dot(ink,168,84,15)+dot(WHITE,161,77,6)+dot(mint,179,91,3))
        flash = star(WHITE,212,42,12)+star(WHITE,225,28,6)
        printout = group('rotate(-10 190 97)', box(IVORY, 94, 76, 42, 44) + box(haze, 97, 79, 36, 30)
                         +dot(sun,121,88,6)+shape(shade,'M97 109V99l11-9 14 12 11-5v12Z')+shape(mint,'M97 109V103l13-3 23 5v4Z'))
        return body + lens + flash + (printout if v > 1 else '')

    if key == 'productivity':
        calendar = (shape(ink,'M112 119L125 47H202L223 119Z') + box(shade,119,39,88,82,5)
                    + box(IVORY,116,36,88,82,5) + box(coral,116,36,88,23,5) + box(coral,116,52,88,7))
        for x in (130,145,160,175,190):
            calendar += dot(ink,x,46,4)+line(ink,4,f'M{x} 32v14')
        for j in range(3):
            for i in range(1 if v%2 else 5):
                x, y = 124+i*15, 66+j*16
                flag = (j<=(v//2) if v%2 else i==(v+1)%5 and j==1)
                calendar += box(shade if flag else haze,x,y,11,10,1)
                if flag:
                    calendar += line(WHITE,2,f'M{x+2} {y+4}l3 3 6-7')
                if v%2:
                    calendar += line(ink,2.5,f'M140 {y+3}h45M140 {y+8}h30')
        pencil = (box(ink,0,0,10,65,2)+box(GOLD,0,0,9,65)+box(coral,0,-6,9,8,2)
                  + line(IVORY,1.4,'M2 5v56')+shape(IVORY,'M0 65l5 12 5-12Z')+shape(ink,'M3 72l2 5 2-5Z'))
        return calendar + group(f'translate(220 45) rotate({(25,18,28,12)[v]})',pencil)

    if key == 'crypto':
        wire = (line(shade,2,'M78 55l14 12h132l17-15M90 85h138l17 15M108 45l17 17h77l14-21')
                + ''.join(dot(ink,x,y,4)+dot(IVORY,x,y,2) for x,y in ((90,85),(78,55),(108,45),(241,52),(245,100),(216,41))))
        coin = (dot(ink,166,77,43)+dot('#d47a34',166,75,41)+dot(GOLD,163,72,41)
                + dot(IVORY,163,72,35)+dot('#ec903d',163,72,33)+dot(GOLD,163,74,31))
        cube = (shape(ink,'M163 48l20 12v25l-20 12-20-12V60Z')
                + shape(shade,'M146 61l17-10 17 10-17 10Z')+line(IVORY,2,'M145 62l18 11 18-11M163 73v21'))
        short = (shape(ink,'M163 48l18 26-18 23-18-23Z')
                 + shape(shade,'M163 51v40l15-17Z')+line(IVORY,1.7,'M146 74l17 7 17-7'))
        pile = ''.join(box(ink,0,y,35,6,3)+box(GOLD,-1,y,35,4,2)+line(IVORY,1.4,f'M4 {y+1}h11') for y in range(0,22,6))
        return wire+coin+(cube if v%2 else short)+group('translate(102 97)',pile)+group('translate(192 97)',pile)+star(WHITE,193,37,9)

    if key == 'data':
        # Three drawers of infrastructure, with an indexed folder in front.
        rack = (box(ink,123,34,85,81,4)+shape(shade,'M124 34L141 25H218Q223 25 223 30V104L208 115V34Z')
                + shape(mint,'M124 34L141 25H219L205 34Z'))
        for j in range(3):
            y = 39 + j*25
            if v < 2:
                rack += (box(IVORY,128,y,74,20,3) + box(ink,134,y+4,36,12,2)
                         + line(mint,2,' '.join(f'M{i} {y+8}v4' for i in range(139,168,5)))
                         + dot(coral if v==j else shade,182,y+10,3)+dot(GOLD,193,y+10,3))
            else:
                rack += (box((mint, sun, haze)[j],128,y,74,20,2)+box(ink,150,y+3,30,12,2)
                         +box(WHITE,152,y+5,26,7,1)+line(shade,1.4,f'M156 {y+8}h14M173 {y+8}h2'))
        folder = (shape(ink,'M93 87V75h21l6 7h28v37H93Z')+box(IVORY,98,79,18,26)+box(WHITE,100,84,44,26,1)
                  + shape(coral,'M92 121L84 86h20l5 5h30l8 30Z')+box(IVORY,103,99,20,6,1))
        return rack+group(('translate(307 0) scale(-1 1)' if v%2 else 'translate(0 0)'),folder)
    raise ValueError('Unknown studio subject ' + str(key))


def draw(key, variant, uid):
    """Produce the content of a single SVG, without a viewBox or edge fade."""
    v = variant % 4
    palette = tuple('#'+hexcode for hexcode in _PALETTES[v].split())
    return ('<g stroke-linecap="round" stroke-linejoin="round">'
            + scene(v, uid, palette) + compose(key, v, palette) + leaves(v, palette) + '</g>')
