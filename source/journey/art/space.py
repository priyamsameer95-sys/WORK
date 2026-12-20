"""Earth observation. Original concept illustrations, never measured satellite imagery."""
from .nature import dot, group, path, pen, rect, sky, mist, IVORY, YELLOW


def _satellite(x, y, size, tilt):
    # Gold foil bus, paired photovoltaic wings, antenna and earthward optics.
    panels = rect('254568', -36, -3, 72, 7, 2) + rect('cce8ee', -36, -3, 72, 3, 1)
    for dx in (-71, 24):
        panels += group(
            rect('113d5f', 0, -14, 47, 30, 2) + rect('b9e5ee', 0, -15, 47, 29, 2)
            + rect('285b95', 2, -13, 43, 25)
            + path('3e83b3', 'M2 12L25-13H45L22 12Z')
            + pen('9bdde7', 'M1 0H46M12-14V13M24-14V13M35-14V13', 1.3),
            dx, 0)
    bus = (rect('193758', -12, 11, 24, 12, 2) + rect('739fb8', -9, 19, 18, 7, 1)
           + rect('153657', -7, 23, 14, 6, 2) + rect('a7f9e9', -4, 26, 8, 2, 1)
           + rect('364965', -8, -19, 16, 8, 2)
           + rect('dc653c', -17, -16, 34, 33, 3)
           + rect('ffc54f', -17, -16, 25, 33, 3)
           + path('ffe79a', 'M-17-13Q-17-16-14-16H8L-17 8Z')
           + pen('fff5c5', 'M-13 10V-11H5', 2)
           + dot('184462', -5, 3, 7) + dot('58bfcd', -5, 3, 4) + dot('e8fef7', -6, 2, 1.7)
           + pen('903f31', 'M12-8V-3M12 1V6', 2))
    dish = (pen('234265', 'M6-11L15-21', 2) + pen('f6e4ac', 'M15-21L24-29', 2)
            + path('639ab9', 'M5-30Q4-8 27-14Z')
            + path('fff5d6', 'M4-32Q4-11 28-14Z') + dot('ff7751', 24, -29, 3))
    return group(panels + bus + dish, x, y, size, tilt)


def _orbit(uid):
    globe = uid + 'globe'
    disc = dot('267ca5', 174, 156, 79)
    stars = ''.join(dot(IVORY, 45 + (i * 61) % 207, 8 + (i * 43) % 125, 1.3 if i % 4 else 1.8)
                    for i in range(23))
    stars += ''.join(group(path(IVORY, 'M0-7L1-1 6 0 1 1 0 7-1 1-6 0-1-1Z'), x, y, s)
                     for x, y, s in [(83, 83, .8), (233, 39, 1), (173, 17, .65)])
    earth = (f'<defs><clipPath id="{globe}">{disc}</clipPath></defs>'
             + dot('8099c7', 174, 156, 84) + dot('c3f7f1', 174, 156, 81) + disc
             + f'<g clip-path="url(#{globe})">'
             + dot('40b1bd', 152, 142, 73)
             + path('7ec879', 'M102 87L153 62 180 78 156 90 143 90 149 96 133 105 135 112 147 121 157 121'
                    ' 170 128 181 139 168 152 135 146 143 136 125 115 111 110Z'
                    'M194 79L168 96 172 101 189 98 196 110 211 107 203 104 212 99 222 111 241 100 228 72Z'
                    'M195 111L182 112 173 123 196 132 200 147 218 145 231 128 211 118 202 118Z')
             + path('c7df76', 'M149 78L162 87 135 92 120 108 110 104ZM191 113L179 121 200 129 217 123 202 120Z')
             + path('469970', 'M209 90L225 111 245 102 244 89ZM206 147L214 120 234 126 226 146Z')
             + path('ddfff9', 'M107 100Q166 61 223 93Q165 66 107 100Z'
                    'M90 136Q113 111 148 111L127 116 143 116Q113 121 90 136Z'
                    'M176 88Q204 88 235 110L207 98 215 104Q195 93 176 88Z'
                    'M162 120Q185 104 215 115L193 113 202 116Q187 114 162 120Z'
                    'M190 142Q219 128 247 142L227 139 232 142Q217 138 190 142Z')
             + '</g>')
    trail = ('<path d="M46 146Q28 83 144 45T264 70" stroke="#afd5f4" stroke-width="1.6" '
             'stroke-dasharray="5 6" stroke-linecap="round"/>')
    return sky(uid, '213d68', '595898') + stars + trail + earth + _satellite(146, 50, .98, -17)


def _surveyor(uid):
    fields = (path('6bb896', 'M0 81Q117 53 256 79V144H0Z')
              + path('c9dc70', 'M0 81L133 70 64 124 0 116ZM142 72L206 80 237 103 158 92Z')
              + path('358467', 'M0 107L112 81 154 95 74 145H0ZM156 77L177 80 198 93 184 89Z')
              + path('f9bb57', 'M83 145L151 103 192 117 220 145ZM144 82L110 79 130 71 138 72Z')
              + path('ffdf7b', 'M82 145L151 103 128 145Z')
              + path('e38249', 'M132 145L153 103 181 114 204 145Z')
              + path('216a57', 'M256 85L216 81 243 101 256 101ZM256 120L213 105 242 145H256Z')
              + path('a3cf61', 'M0 136L107 95 118 104 53 144H0ZM177 110L201 120 220 144 202 144Z')
              + pen('e7ecaa', 'M44 144L118 103 78 84M86 144L152 102 203 120M134 144L152 103M205 144L179 111M233 144L205 110M247 103L213 80', 2)
              + path('fff6d9', 'M0 98Q51 88 97 86C185 84 156 97 256 101V124C181 109 177 96 114 93Q66 89 0 105Z')
              + path('4199b6', 'M0 100Q54 89 97 87C164 85 180 99 256 104V121C180 105 175 96 114 92Q66 88 0 103Z')
              + pen('85e4e1', 'M132 90Q141 90 154 93M185 100Q211 108 232 110M227 112L254 116', 1.7))
    beam = ('<path fill="#fffbcc" fill-opacity=".55" d="M153 61L169 62 135 115 88 105Z"/>'
            + pen('fffada', 'M153 62L88 105 135 115 169 62', 1.5))
    return (sky(uid, '98c9ef', 'ffefd4') + dot(YELLOW, 232, 60, 18)
            + mist(80, 51, .86) + mist(212, 66)
            + path('98c8b5', 'M0 83L65 56 112 71 129 68 169 75 193 65 207 69 225 59 256 66V88Z')
            + fields + beam + _satellite(168, 45, .95, 18))


def _river(uid):
    # Contours and vegetated banks recede from the river on both sides.
    line = 'M96-12C76 61 242 7 212 52C197 75 99 48 112 85C126 125 244 81 214 156'
    contours = ''.join(pen(c, line, w) for w, c in [
        (147, 'e79153'), (129, 'f9be5f'), (103, 'ffe08a'), (84, 'b9cf68'),
        (59, '78b86b'), (42, '35856c'), (30, '175e56'), (20, 'fff0ad'),
        (15, '49c3cd'), (9, '1276a0')])
    branches = 'M142 64Q128 43 99 41T47 27T-5 10M178 105Q163 126 134 124T72 154M211 40Q237 30 261 6'
    inset = (pen('fff9db', 'M110 50V29H131M213 29H234V50M234 98V119H213M131 119H110V98', 3.5)
             + dot('193d5d', 166, 62, 10) + dot('fff4ce', 166, 62, 8) + dot('e56745', 166, 62, 5))
    return (rect('ce6747', 0, 0, 256, 144) + contours
            + pen('4ca470', branches, 13) + pen('f8df99', branches, 7)
            + pen('1885a7', branches, 4) + pen('1276a0', line, 9) + inset)


def _storm(uid):
    ocean = (sky(uid, '244f7d', '3897af')
             + path('72b474', 'M0 0H107L89 19 100 29 81 31 95 58 64 79 79 104 59 117 75 144H0Z'
                    'M256 0H210L206 12 226 16 232 29 256 36Z')
             + path('c5cc71', 'M0 0H97L80 19 82 44 62 69 56 103 43 122 56 144H0Z'
                    'M256 0H221L229 6 242 10 247 24 256 28Z'))
    arm = (path('addef0', 'M-17 5C-33-37 50-65 74-12Q88 17 62 48C98-28 9-43 3 7Z')
           + path('f2fffa', 'M-15 5C-28-35 41-60 68-19Q82 4 74 24C81-25 14-47 2 6Z')
           + path('e0f9ff', 'M-28-12Q-12-66 53-44Q-5-58-28-12Z')
           + path('84cedf', 'M-10-47Q43-77 81-28Q43-67-10-47Z')
           + dot('dbf6fd', 29, -39, 3) + dot('f2fffa', 48, -30, 6)
           + dot('f5fafa', 20, -35, 6) + dot('cdf1f7', -17, -47, 2))
    vortex = (dot('bceef4', 0, 0, 19) + ''.join(group(arm, angle=i*120) for i in range(3))
              + dot('f9fffb', 0, 0, 12) + dot('247aa0', 0, 0, 7) + dot('163961', 1, 1, 5))
    return (ocean + group(vortex, 178, 84, .95, 20) + mist(243, 126, .84, 'd9fbff')
            + mist(91, 98, .67, 'f3ffff') + mist(107, 131, .95, '9ddae9')
            + _satellite(117, 43, .7, -23))


def scene(variant):
    """Return a self-contained 256 × 144 card illustration, numbered 1–4."""
    uid = f'satellite{variant}_'
    art = {1: _orbit, 2: _surveyor, 3: _river, 4: _storm}[variant](uid)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 144" fill="none">'
            f'<defs><linearGradient id="{uid}fade"><stop stop-color="#fff"/>'
            f'<stop offset=".42" stop-color="#fff" stop-opacity="0"/></linearGradient></defs>'
            f'{art}<rect width="256" height="144" fill="url(#{uid}fade)"/></svg>')
