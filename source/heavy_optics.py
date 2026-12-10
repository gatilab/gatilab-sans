"""Compatible geometric bowl corrections for Gatilab Sans at weights 800–900."""
from math import asin, cos, pi, radians, sin, tan
from fontTools.misc.roundTools import otRound
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.varLib.instancer import instantiateVariableFont


def arc(points, start, end, center, radii, first, last):
    """An elliptical arc with the existing run of implied quadratic points."""
    indices = list(range(start + 1, end)) if end > start else list(range(start + 1, len(points))) + list(range(end))
    count = len(indices)
    step = (last - first) / count
    cx, cy = center
    rx, ry = radii
    for k, i in enumerate(indices):
        angle = first + (k + .5) * step
        points[i] = (cx + rx * cos(angle) / cos(step / 2), cy + ry * sin(angle) / cos(step / 2))
    points[start] = (cx + rx * cos(first), cy + ry * sin(first))
    points[end] = (cx + rx * cos(last), cy + ry * sin(last))


def geometric_b(p):
    left, bottom = p[0]
    upright, ascender = p[2]
    right = p[12][0]
    top, low = p[7][1], p[17][1]
    center = (p[7][0] + p[17][0]) / 2 + 7
    cy, ry = (top + low) / 2, (top - low) / 2
    # Both outer arcs enter the stem directly, with no intermediate flat or kink.
    angle = pi - asin((p[3][1] - cy) / ry)
    arc(p, 3, 7, (center, cy), ((upright - center) / cos(angle), ry), angle, pi / 2)
    arc(p, 7, 12, (center, cy), (right - center, ry), pi / 2, 0)
    arc(p, 12, 17, (center, cy), (right - center, ry), 0, -pi / 2)
    foot = upright - 4
    angle = -pi - asin((p[20][1] - cy) / ry)
    arc(p, 17, 20, (center, cy), ((foot - center) / cos(angle), ry), -pi / 2, angle)
    p[0], p[1], p[2], p[21] = (left, bottom), (left, ascender), (upright, ascender), (foot, bottom)
    # Four tangent-continuous quarters create one oval, including at the stem.
    cx = (p[22][0] + p[31][0]) / 2
    rx = (p[31][0] - p[22][0]) / 2 + 14
    cy = (p[26][1] + p[35][1]) / 2
    ry = (p[35][1] - p[26][1]) / 2 + 3
    for i, j, angle in [(22,26,pi), (26,31,1.5*pi), (31,35,2*pi)]:
        arc(p,i,j,(cx,cy),(rx,ry),angle,angle+pi/2)
    # The last counter segment wraps to its own first point.
    counter = p[22:]
    arc(counter,13,0,(cx,cy),(rx,ry),pi/2,pi)
    p[22:] = counter


def terminal_angle(center, radii, inner_tip, cut):
    """Intersect the outside ellipse with the terminal cut through its inner tip."""
    cx, cy = center
    rx, ry = radii
    ix, iy = inner_tip
    low, high = -pi / 2, 0
    for _ in range(28):
        angle = (low + high) / 2
        x, y = cx + rx * cos(angle), cy + ry * sin(angle)
        if y - iy + tan(cut) * (x - ix) < 0:
            low = angle
        else:
            high = angle
    return (low + high) / 2


def geometric_e(p):
    left, right = p[15][0], p[25][0]
    bottom, top = p[10][1], p[20][1]
    cx, cy = (left + right)/2, (bottom + top)/2
    rx, ry = (right - left)/2, (top - bottom)/2
    # End the lower arc on a radial cut; the previous tip reversed curvature.
    theta = radians(-43)
    for i,j,angle in [(10,15,-pi/2),(15,20,-pi),(20,25,-1.5*pi)]:
        arc(p,i,j,(cx,cy),(rx,ry),angle,angle-pi/2)
    bar = p[0][1] + 7
    p[26] = (right,bar)
    p[0] = (p[0][0]-4,bar)
    inner_low = p[4][1]-6
    irx, iry = (rx * .56, cy-inner_low)
    # The lower opening flows out of the counter without dipping below its extremum.
    arc(p,4,6,(cx,cy),(irx,iry),-pi/2,theta)
    cut = terminal_angle((cx, cy), (rx, ry), p[6], radians(21))
    arc(p,7,10,(cx,cy),(rx,ry),cut,-pi/2)
    p[1] = (p[0][0]+2,bar-37)
    p[2] = (p[0][0]+30,inner_low+7)
    p[3] = (cx-27,inner_low)
    eye_base = p[27][1]-17
    eye_height = p[32][1]+16-eye_base
    eye_width = (p[28][0]-p[27][0])/2 + 21
    arc(p,28,32,(cx,eye_base),(eye_width,eye_height),0,pi/2)
    eye=p[27:]
    arc(eye,5,0,(cx,eye_base),(eye_width,eye_height),pi/2,pi)
    p[27:]=eye


def italic_e(p):
    # Preserve the italic's rising crossbar; use a smooth oval for the bowl and
    # align the terminal with the direction of the lower curve.
    left, right = p[16][0], p[27][0]
    bottom, top = p[12][1],p[22][1]
    cx,cy=(left+right)/2,(bottom+top)/2
    rx,ry=(right-left)/2,(top-bottom)/2
    theta=radians(-41)
    arc(p,12,16,(cx,cy),(rx,ry),-pi/2,-pi)
    arc(p,16,22,(cx,cy),(rx,ry),pi,pi/2)
    # The italic loop turns above the bowl's midpoint.
    arc(p,22,27,(cx,p[27][1]),(rx,top-p[27][1]),pi/2,0)
    arc(p,4,8,(cx,cy),(rx*.59,cy-p[4][1]+7),-pi/2,theta)
    cut = terminal_angle((cx, cy), (rx, ry), p[8], radians(32))
    arc(p,9,12,(cx,cy),(rx,ry),cut,-pi/2)
    p[0]=(p[0][0]-6,p[0][1]+3)
    p[1]=(p[0][0]+1,p[0][1]-18)
    p[2]=(p[0][0]+19,p[4][1]+5)
    p[3]=(cx-24,p[4][1])
    p[28]=(right,p[28][1])
    # A tilted oval softens the lower-left end of the italic eye at Black.
    eye = p[31:]
    eye_x = (min(x for x,_ in eye)+max(x for x,_ in eye))/2
    eye_y = (min(y for _,y in eye)+max(y for _,y in eye))/2
    radii = ((max(x for x,_ in eye)-min(x for x,_ in eye))*.69, 36.)
    for i,j,a,b in [(0,3,pi,2*pi),(3,7,2*pi,2.55*pi),(7,0,2.55*pi,3*pi)]:
        arc(eye,i,j,(0,0),radii,a,b)
    angle = radians(31)
    oval = [(eye_x+x*cos(angle)-y*sin(angle), eye_y+x*sin(angle)+y*cos(angle)) for x,y in eye]
    # Retain the sloping lower edge of the lighter italic's eye.
    p[31:] = [((x + ox) / 2, (y + oy) / 2) for (x, y), (ox, oy) in zip(p[31:], oval)]


def outline_descendants(font, roots):
    """Find the accent composites that share a root's compatible points."""
    base=font['glyf']
    by_shape = {n: [] for n in roots}
    for root in by_shape:
        ref=base[root]
        size=len(ref.coordinates)
        for name in font.getGlyphOrder():
            glyph=base[name]
            if glyph.numberOfContours < ref.numberOfContours: continue
            if glyph.endPtsOfContours[:ref.numberOfContours] != ref.endPtsOfContours: continue
            if list(glyph.coordinates[:size])==list(ref.coordinates):
                by_shape[root].append(name)
    return by_shape


def apply_heavy_optics(font, italic):
    from heavy_joins import geometric_a_crown, redraw
    axis=font['fvar'].axes[0]
    norm=lambda w:(w-axis.defaultValue)/(axis.maxValue-axis.defaultValue)
    # One continuous segment joins the accepted 799 drawing to the Black
    # endpoint. A separate full-strength master at 800 caused a visible switch.
    region = {'wght': (norm(799), 1., 1.)}
    slant=-tan(radians(font['post'].italicAngle))
    unit=font['head'].unitsPerEm/1000
    base=font['glyf']
    roots = [*'abdeghmnpqru', 'g.ss03'] + (['a.cv11'] if italic else [])
    by_shape = outline_descendants(font, roots)
    endpoint = instantiateVariableFont(font, {'wght': 900})
    for name, descendants in by_shape.items():
        original = endpoint['glyf'][name].coordinates
        points = [((x-slant*y)/unit, y/unit) for x,y in original]
        if name == 'e':
            (italic_e if italic else geometric_e)(points)
        else:
            redraw(name, points, italic)
        if name == 'a' and not italic:
            geometric_a_crown(points)
        deltas = [(otRound((x+slant*y)*unit-a), otRound(y*unit-b))
                  for (x,y),(a,b) in zip(points,original)]
        for other in descendants:
            tail = len(base[other].coordinates) - len(points) + 4
            font['gvar'].variations[other].append(TupleVariation(region.copy(), deltas + [(0,0)]*tail))
    if not italic:
        # Fit the full crown at ExtraBold as well as Black, with a gradual
        # approach from 750 and interpolation between the two geometric fits.
        crown = instantiateVariableFont(font, {'wght': 800})['glyf']['a'].coordinates
        geometric = list(crown)
        geometric_a_crown(geometric)
        deltas = [(otRound(x-a), otRound(y-b)) for (x, y), (a, b) in zip(geometric, crown)]
        support = {'wght': (norm(750), norm(800), norm(900))}
        for name in by_shape['a']:
            tail = len(base[name].coordinates) - len(deltas) + 4
            font['gvar'].variations[name].append(TupleVariation(support.copy(), deltas + [(0,0)]*tail))
    return by_shape
