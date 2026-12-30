"""Emit one independently explodable 铺作 from the 54-profile schedule.

The local wall is tangent to X, the cantilever extends towards -Y, and the
origin is at the bottom of the plinth.  The same interface places column,
infill, corner and balcony brackets and standalone museum specimens.
"""

from math import cos, pi, radians, sin

from . import mortise_tenon as wood
from .specs import DOUGONG_TAXONOMY

PLINTH = {'plain': 0, 'hump': 7, 'post': 10}
OUT = -pi / 2


def height(profile):
    """Bottom to top of the purlin bearing, in metres."""
    fen = profile['fen_mm'] / 1000
    jumps = profile['chao'] + profile['ang']
    return (PLINTH[profile['plinth']] + 12 + jumps * 21 + 27) * fen


def reach(profile):
    """Normal offset to the centre of the upper bearing, in metres."""
    return (profile['chao'] + profile['ang']) * profile['mm']['jump'] / 1000


def build_cluster(s, profile, origin=(0, 0, 0), angle=0, assembly='museum'):
    """Seat the cluster and return its timber instances in assembly order.

    Each jump advances a seat by one step and one 足材. In a 偷心 schedule
    jumps 1 and 3 omit the intermediate transverse stack. The last crossing
    always carries the 令拱 and 耍头. Corner wing bearings turn into the two
    adjacent wall directions on top of the rear transverse stack.
    """
    if isinstance(profile, str):
        profile = DOUGONG_TAXONOMY[profile]
    fen = profile['fen_mm'] / 1000
    jump = profile['step_fen']
    turn = profile.get('turn_fen', {})
    span = turn.get('tie', profile['span_fen'])
    count = profile['chao'] + profile['ang']
    if not (count == profile['tiers'] - 3 and 1 <= count <= 4):
        raise ValueError('Inconsistent jump count for ' + profile['id'])
    film = s.detail == 'film'
    corner = profile['role'] == 'corner'
    fan = corner and profile['zone'] in ('outer', 'veranda') and count >= 2
    plinth = profile['plinth']
    z0 = PLINTH[plinth]
    components = []
    c, t = cos(angle), sin(angle)

    def put(mesh, name, x, d, z, yaw=0, mat='elm'):
        pos = (origin[0] + fen * (x * c + d * t), origin[1] + fen * (x * t - d * c), origin[2] + fen * z)
        obj = s.add(
            mesh,
            mat,
            pos,
            (0, 0, angle + yaw),
            fen,
            name=name,
            level=profile['level'],
            group='bracket',
            type_id=profile['id'],
            assembly=assembly,
            piece=len(components),
        )
        components.append(obj)

    # A horizontal 昂形耍头 at the veranda and upper eaves is not an
    # additional inclined lever. Keep its semantic label distinct.
    beaked_head = profile['zone'] == 'veranda' or (profile['zone'] == 'outer' and profile['level'] >= 5)

    def wings(x, d, z, jump_no):
        """An octagon turns through 45°. Each wing leaves its own saddle."""
        if jump_no > profile['chao']:
            kind = '下昂'
        elif jump_no == count and beaked_head:
            kind = '昂形耍头'
        else:
            kind = '华拱'
        for degrees in profile['axes_deg']:
            if not degrees:
                continue
            yaw = OUT + radians(degrees)
            off = x if degrees > 0 else -x
            put(wood.dou('tip', film), '散斗', off, d, z, yaw, 'elmRed')
            name = '耍头' if kind == '昂形耍头' else kind
            put(wood.wing(kind, film), name, off, d, z + 6, yaw, 'elmLight')

    def corner_fan(x, d, z, j):
        """Two staggered courses turn from one face into its neighbour.

        A lies along one oblique arm and B returns perpendicular to A.
        Projecting the displacement between the two seats onto their axes
        gives the exact crossing distances for the upper and lower laps.
        """
        pitch = turn.get('pitch', jump - 5)
        top = turn.get('upper_seat', x)
        blade = turn.get('blade', jump + 27)
        back = x - 9
        for degrees in profile['axes_deg']:
            if not degrees:
                continue
            sign = 1 if degrees > 0 else -1
            az = radians(abs(degrees))
            u, v = sin(az), cos(az)
            a, b = OUT + sign * az, OUT + sign * (az - pi / 2)
            bx, bd = sign * (x + pitch * u), d + pitch * v
            ax, ad = sign * top, d + jump
            da, db = pitch - jump * v, jump * u
            if turn:
                # Offset the two feet to clear the adjacent infill's arms.
                da -= (top - x) * u
                db -= (top - x) * v
            cx, cd = ax + sign * da * u, ad + da * v
            # Turn the saddle with its own supporting axis. No touching
            # corners, false common pivot or duplicate stack at the post.
            put(wood.dou('tip', film), '散斗', sign * x, d, z + 15, a, 'elmLight')
            put(wood.turned_arm(back, pitch, film), '慢拱', sign * x, d, z + 21, a)
            put(wood.dou('tip', film), '散斗', bx, bd, z + 36, b, 'elmRed')
            put(wood.return_arm(db, film), '华拱', bx, bd, z + 42, b, 'elm')
            inner = None
            if profile['rhythm'] == 'full':
                put(wood.dou('tip', film), '散斗', ax, ad, z + 36, a, 'elmLight')
            else:
                # A skipped crossing has no transverse seat at (ax,ad).
                # Carry the inner heel from the rear arm by a second return.
                inner = -jump * v
                put(wood.dou('tip', film), '散斗', ax, d, z + 36, b, 'elmRed')
                put(wood.return_arm(db, film), '华拱', ax, d, z + 42, b, 'elm')
            lever = j + 2 > profile['chao']
            pointed = lever or (j + 2 == count and beaked_head)
            name = '下昂' if lever else '耍头' if pointed else '慢拱'
            put(
                wood.turned_head(top - 9, da, blade, pointed, film, inner),
                name,
                ax,
                ad,
                z + 42,
                a,
                'elmLight',
            )
            if j + 2 == count:
                yaw = OUT + sign * (pi / 2 - az) if turn else sign * (pi / 2 - az)
                if turn:
                    cx -= sign * 3 * u
                    cd -= 3 * v
                put(wood.dou('tip', film), '散斗', cx, cd, z + 57, yaw, 'elm')
                put(wood.packing(48, film), '替木', cx, cd, z + 63, yaw, 'elmRed')

    if plinth != 'plain':
        name = '驼峰' if plinth == 'hump' else '蜀柱'
        put(wood.plinth(plinth, film), name, 0, 0, 0, mat='elmRed')
    base = 'corner' if corner else 'cap' if plinth == 'plain' else 'infill'
    put(wood.dou(base, film), '栌斗', 0, 0, z0)

    back_lap = False
    for j in range(count + 1):
        d = j * jump
        z = z0 + 12 + j * 21
        terminal = j == count
        transverse = terminal or j % 2 == 0 or profile['rhythm'] == 'full'
        if j:
            if transverse:
                put(wood.dou('cross', film), '交互斗', 0, d, z - 6, mat='elmRed')
            else:
                put(wood.dou('tip', film), '散斗', 0, d, z - 6, OUT, 'elmRed')

        if terminal:
            radial_kind = '昂形耍头' if beaked_head else '耍头'
            name = '耍头'
        else:
            radial_kind = name = '华拱' if j < profile['chao'] else '下昂'
        put(
            wood.radial(jump, radial_kind, transverse, back_lap, film, d if fan else 0),
            name,
            0,
            d,
            z,
            OUT,
            'elmLight' if name == '下昂' else 'elm',
        )
        if fan:
            # The continuous heel bears on the column axis even at a skipped
            # jump, rather than ending unsupported just behind its throw.
            put(wood.dou('center', film), '齐心斗', 0, 0, z + 15, 0 if terminal else OUT, 'elmRed')
            if terminal:
                put(wood.packing(span, film), '柱头枋', 0, 0, z + 21, mat='elm')
        back_lap = False
        if not transverse:
            continue

        seat = '令拱' if terminal else '瓜子拱' if j else '泥道拱'
        length = min(72, span) if terminal else min(88, span) if fan else 62
        bearing = None
        if turn and not terminal:
            length = turn['upper' if j else 'lower']
            bearing = turn['upper_seat' if j else 'lower_seat']
        put(wood.transverse(length, seat, film, bearing), seat, 0, d, z)
        offset = bearing if bearing else length / 2 - 8
        if corner and count == 1 and not terminal:
            wings(offset, d, z + 15, 1)
            continue
        if fan and not terminal:
            if j % 2 == 0 and j + 2 <= count:
                corner_fan(offset, d, z, j)
            elif j % 2 == 0:
                # One course remains. Seat a final pair of shortened returns.
                wings(offset, d, z + 15, j + 1)
            if j:
                put(wood.dou('center', film), '齐心斗', 0, d, z + 15, OUT, 'elmRed')
            continue
        for sign in (-1, 1):
            put(wood.dou('tip', film), '散斗', sign * offset, d, z + 15, mat='elmLight')
        put(wood.dou('cross', film), '齐心斗', 0, d, z + 15, mat='elmRed')

        if terminal:
            rail, end = wood.crown(span, film)
            put(rail, '撩檐枋', 0, d, z + 21, mat='elmRed')
            put(end, '衬方头', 0, d, z + 21, OUT)
        else:
            put(wood.transverse(span, '慢拱', film), '慢拱', 0, d, z + 21)
            back_lap = True
            if corner and j + 2 <= count:
                # Doubled wings carry both adjacent faces. Their turn starts
                # at the bearing, not by duplicating a whole stack at a post.
                wings(min(span / 2 - 9, 28), d, z + 36, j + 2)
    return components
