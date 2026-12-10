"""Heavy lowercase constructions using the existing Galley quadratic topology."""
from math import asin, cos, pi, radians
from heavy_optics import arc, geometric_b


def oval(points, start, stops, cx, cy, rx, ry):
    """Replace the four quarters of a closed, counterclockwise counter."""
    counter = points[start:stops[-1]]
    a,b,c = [n-start for n in stops[:3]]
    angle = pi
    for i,j in ((0,a),(a,b),(b,c),(c,0)):
        arc(counter, i, j, (cx,cy), (rx,ry), angle, angle+pi/2)
        angle += pi/2
    points[start:stops[-1]] = counter


def shoulder(p, i, j, side_x, join_y, cx, top, spring, right=False):
    """An elliptical shoulder entering a straight stem, without a shelf or spur."""
    theta = asin((join_y-spring)/(top-spring))
    if not right:
        theta = pi-theta
    angles = (pi/2,theta) if right else (theta,pi/2)
    arc(p,i,j,(cx,spring),((side_x-cx)/cos(theta),top-spring),*angles)


def inner_arch(p, right, crown, left, xright, xleft, spring, top):
    cx=(xright+xleft)/2
    for i,j,a in ((right,crown,0),(crown,left,pi/2)):
        arc(p,i,j,(cx,spring),((xright-xleft)/2,top-spring),a,a+pi/2)


def left_bowl(p, counter_left=0, counter_top=0):
    stem=p[19][0]
    outer=(p[20][0]+p[21][0])/2
    cx=(p[4][0]+p[15][0])/2-4
    top,low=p[15][1],p[4][1]
    cy,ry=(top+low)/2,(top-low)/2
    rx=cx-p[9][0]
    lower=asin((p[1][1]-cy)/ry)
    upper=asin((p[18][1]-cy)/ry)
    arc(p,1,4,(cx,cy),((stem-cx)/cos(lower),ry),lower,-pi/2)
    arc(p,4,9,(cx,cy),(rx,ry),-pi/2,-pi)
    arc(p,9,15,(cx,cy),(rx,ry),-pi,-1.5*pi)
    arc(p,15,18,(cx,cy),((stem-cx)/cos(upper),ry),pi/2,upper)
    p[0]=(stem,p[0][1]);p[20]=(outer,p[20][1]);p[21]=(outer,p[21][1])
    eye_cx=(p[22][0]-counter_left+p[31][0])/2
    eye_cy=(p[26][1]+p[35][1]+counter_top)/2
    eye_rx=(p[31][0]-p[22][0]+counter_left)/2+12
    eye_ry=(p[35][1]+counter_top-p[26][1])/2+4
    oval(p,22,(26,31,35,len(p)),eye_cx,eye_cy,eye_rx,eye_ry)


def single_arch(p):
    last=len(p)-1
    outer_left=p[0][0]
    stem=(p[2][0]+p[last][0])/2
    outer_right=p[12][0]
    spring=(p[11][1]+p[14][1])/2
    top=p[7][1]
    cx=p[7][0]+5
    p[1]=(outer_left,p[1][1]);p[2]=(stem,p[2][1])
    shoulder(p,3,7,stem,p[3][1]-6,cx,top,spring)
    arc(p,7,11,(cx,spring),(outer_right-cx,top-spring),pi/2,0)
    xright=p[13][0]+4
    p[13]=(xright,p[13][1]);p[last]=(stem,p[last][1])
    inner_arch(p,14,17,last-1,xright,stem,(p[14][1]+p[last-1][1])/2,p[17][1]+6)


def double_arch(p, italic):
    crown1,saddle,crown2,outer,heel,inner,top2,midright,midleft,inner1,top1,last=(
        (6,9,12,16,17,19,22,26,28,29,32,38) if italic else
        (7,10,13,17,18,20,23,28,30,31,34,40))
    stem=(p[2][0]+p[last][0])/2
    xright=p[heel][0]
    spring=p[outer][1]-6
    c1,c2=p[crown1][0]+3,p[crown2][0]+3
    mid_x=p[saddle][0]-2
    valley=p[saddle][1]-24
    p[1]=(p[0][0],p[1][1]);p[2]=(stem,p[2][1])
    shoulder(p,3,crown1,stem,p[3][1]-6,c1,p[crown1][1],spring)
    shoulder(p,crown1,saddle,mid_x,valley,c1,p[crown1][1],spring,True)
    shoulder(p,saddle,crown2,mid_x,valley,c2,p[crown2][1],spring)
    arc(p,crown2,outer,(c2,spring),(xright-c2,p[crown2][1]-spring),pi/2,0)
    l2=p[midright+1][0]-3;r2=p[inner-1][0]+3
    p[midright+1]=(l2,0);p[inner-1]=(r2,0)
    inner_arch(p,inner,top2,midright,r2,l2,(p[inner][1]+p[midright][1])/2,p[top2][1]+6)
    r1=p[midleft][0]+3;p[midleft]=(r1,0);p[last]=(stem,0)
    inner_arch(p,inner1,top1,last-1,r1,stem,(p[inner1][1]+p[last-1][1])/2,p[top1][1]+6)


def arm(p):
    left=p[0][0];stem=(p[2][0]+p[-1][0])/2
    top=p[7][1];end=p[8][0]-2;cx=end-12
    spring=p[-2][1]+18
    p[1]=(left,p[1][1]);p[2]=(stem,p[2][1]);p[-1]=(stem,0)
    shoulder(p,3,7,stem,p[3][1]-10,cx,top,spring)
    p[8]=(end,top);p[9]=(end,p[9][1]+4)
    arc(p,9,len(p)-2,(end,spring),(end-stem,p[9][1]-spring),pi/2,pi)


def cup(p):
    outer_left=p[0][0];left=p[1][0]-4;right=p[11][0]+3;outer_right=p[12][0]
    inner_y=(p[2][1]+p[10][1])/2
    low=p[5][1]-6;cx=(left+right)/2
    arc(p,2,5,(cx,inner_y),((right-left)/2,inner_y-low),pi,1.5*pi)
    arc(p,5,10,(cx,inner_y),((right-left)/2,inner_y-low),1.5*pi,2*pi)
    p[1]=(left,p[1][1]);p[11]=(right,p[11][1]);p[13]=(outer_right,0);p[14]=(right,0)
    cx=p[18][0]-3;sy=p[22][1];ry=sy-p[18][1];theta=asin((p[15][1]-sy)/ry)
    arc(p,15,18,(cx,sy),((right-cx)/cos(theta),ry),theta,-pi/2)
    arc(p,18,22,(cx,sy),(cx-outer_left,ry),-pi/2,-pi)


def geometric_a_crown(points):
    """Fit the outer crown and inner hook to ellipses through their terminals."""
    for left, top, right in ((0, 5, 9), (35, 32, 29)):
        left_x, left_y = points[left]
        right_x, spring = points[right]
        height = points[top][1] - spring
        angle = pi - asin((left_y - spring) / height)
        # The left terminal and vertical right stem determine the ellipse width.
        radius = (right_x - left_x) / (1 - cos(angle))
        center = (right_x - radius, spring)
        radii = (radius, height)
        if left < right:
            arc(points, left, top, center, radii, angle, pi / 2)
            arc(points, top, right, center, radii, pi / 2, 0)
        else:
            arc(points, right, top, center, radii, 0, pi / 2)
            arc(points, top, left, center, radii, pi / 2, angle)


def double_a(p):
    top=p[5][1];cx=p[5][0]-3;right=p[9][0];sy=p[9][1]+8
    # Concentric crown and inner hook; a clean, nearly horizontal entry cut.
    theta=pi-0.34
    arc(p,0,5,(cx,sy),((p[0][0]-cx)/cos(theta),top-sy),theta,pi/2)
    arc(p,5,9,(cx,sy),(right-cx,top-sy),pi/2,0)
    for n in (10,11,12):p[n]=(right,p[n][1])
    stem=p[28][0]+6;p[13]=(stem,0);p[14]=(stem,38);p[15]=(stem,p[15][1]+2)
    low=p[18][1];lx=p[23][0];lc=p[18][0];ly=p[23][1]
    theta=asin((p[15][1]-ly)/(ly-low))
    arc(p,15,18,(lc,ly),((stem-lc)/cos(theta),ly-low),theta,-pi/2)
    arc(p,18,23,(lc,ly),(lc-lx,ly-low),-pi/2,-pi)
    p[27]=(p[27][0],p[28][1]-10);p[26]=(p[27][0]-64,p[27][1]-7)
    p[24]=(lx,ly+53);p[25]=(lx+63,p[27][1]-18)
    p[28]=(stem,p[28][1]);p[29]=(stem,sy)
    arc(p,29,32,(cx,sy),(stem-cx,p[32][1]+23-sy),0,pi/2)
    theta=pi-.55
    arc(p,32,35,(cx,sy),((p[35][0]-cx)/cos(theta),p[32][1]-sy),pi/2,theta)
    # Lower counter opens into the stem with one continuous incline.
    left=p[40][0]-16;right=stem;cx=(left+right)/2;cy=p[40][1]+6
    rx=(right-left)/2;ry=(p[36][1]-p[43][1])/2+14
    arc(p,37,40,(cx,cy),(rx,ry),pi/2,pi)
    arc(p,40,43,(cx,cy),(rx,ry),pi,1.5*pi)
    arc(p,43,48,(cx,cy),(rx,ry),1.5*pi,2*pi)
    # Give the inclined roof and its first curve a common tangent at their join.
    roof_slope = 0.15
    p[36] = (right, p[37][1] + roof_slope * (right - p[37][0]))
    p[38] = (p[38][0], p[37][1] - roof_slope * (p[37][0] - p[38][0]))


def double_g(p):
    top=p[45][1];right=p[7][0];left=p[40][0]
    cx=(left+right)/2;cy=p[7][1];rx=(right-left)/2;ry=top-cy
    # Draw the top bowl and its ear separately from the narrow connecting neck.
    outer=p[:47];arc(outer,40,45,(cx,cy),(rx,ry),pi,pi/2)
    arc(outer,45,0,(cx,cy),(rx,ry),pi/2,radians(54))
    outer[1]=(outer[2][0]-65,outer[2][1]+1)
    outer[3]=(outer[2][0]-4,outer[3][1]+13)
    t=radians(31);arc(outer,5,7,(cx,cy),(rx,ry),t,0)
    outer[4]=(outer[5][0]+21,outer[3][1]+8)
    arc(outer,7,12,(cx,cy),(rx,ry),0,-pi/2)
    arc(outer,12,14,(cx,cy),(rx,ry),-pi/2,-pi/2-.30)
    ny=outer[12][1]-50;nx=outer[14][0]-32
    outer[15]=(nx,outer[14][1]-13);outer[16]=(nx,ny+15)
    outer[17]=(nx,ny);outer[18]=(nx+32,ny);outer[19]=(outer[19][0],ny)
    bx=(outer[31][0]+outer[22][0])/2;by=outer[22][1]-7
    brx=(outer[22][0]-outer[31][0])/2;bry=by-outer[27][1]
    arc(outer,22,27,(bx,by),(brx,bry),0,-pi/2)
    arc(outer,27,31,(bx,by),(brx,bry),-pi/2,-pi)
    outer[20]=(outer[19][0]+95,ny);outer[21]=(outer[22][0],ny-56)
    outer[32]=(outer[31][0],by+54);outer[33]=(outer[31][0]+69,by+86)
    outer[34]=(outer[35][0],outer[35][1]-29)
    outer[36]=(outer[35][0],outer[37][1]-30)
    angle=radians(222)
    arc(outer,37,40,(cx,cy),(rx,ry),angle,pi)
    p[:47]=outer
    oval(p,47,(51,55,59,63),cx,cy,(p[55][0]-p[47][0])/2+15,(p[59][1]-p[51][1])/2+5)
    eye=p[63:];ecx=bx;ecy=(p[66][1]+p[73][1])/2-3
    erx=(p[70][0]-p[63][0])/2+13;ery=(p[73][1]-p[66][1])/2+3
    for i,j,a,b in [(0,3,pi,1.5*pi),(3,7,1.5*pi,2*pi),(7,10,0,radians(70)),(11,0,radians(110),pi)]:
        arc(eye,i,j,(ecx,ecy),(erx,ery),a,b)
    p[63:]=eye


def single_g(p):
    # The upright descender needs one fewer off-curve point than the italic.
    tail = len(p) - 35
    lower_join, bottom, left, top, upper_join = [tail+i for i in (1, 4, 8, 14, 17)]
    start, low, far, crown = [tail+i for i in (18, 22, 27, 30)]
    stem = p[0][0]
    right = (p[1][0]+p[2][0])/2
    p[1] = (right,p[1][1])
    cx = (p[bottom][0]+p[top][0])/2-4
    cy = (p[bottom][1]+p[top][1])/2
    rx, ry = cx-p[left][0], p[top][1]-cy
    lo, hi = asin((p[lower_join][1]-cy)/ry), asin((p[upper_join][1]-cy)/ry)
    arc(p,lower_join,bottom,(cx,cy),((stem-cx)/cos(lo),ry),lo,-pi/2)
    arc(p,bottom,left,(cx,cy),(rx,ry),-pi/2,-pi)
    arc(p,left,top,(cx,cy),(rx,ry),-pi,-1.5*pi)
    arc(p,top,upper_join,(cx,cy),((stem-cx)/cos(hi),ry),pi/2,hi)
    bx, by = p[6][0], p[2][1]
    arc(p,2,6,(bx,by),(right-bx,by-p[6][1]),0,-pi/2)
    arc(p,6,9,(bx,by),(bx-p[9][0]+18,by-p[6][1]),-pi/2,radians(-143))
    arc(p,10,13,(bx,by),(bx-p[10][0]+14,by-p[13][1]),radians(-143),-pi/2)
    arc(p,13,tail,(bx,by),(stem-bx,by-p[13][1]),-pi/2,0)
    ex, ey = (p[start][0]+p[far][0])/2, (p[low][1]+p[crown][1])/2
    oval(p,start,(low,far,crown,len(p)),ex,ey,(p[far][0]-p[start][0])/2+12,(p[crown][1]-p[low][1])/2+3)


def redraw(name, points, italic):
    if name in ('b','p'): geometric_b(points)
    elif name in ('d','q'): left_bowl(points)
    elif name=='a' and italic: left_bowl(points, counter_left=8, counter_top=6)
    elif name=='a': double_a(points)
    elif name in ('h','n'): single_arch(points)
    elif name=='m': double_arch(points,italic)
    elif name=='r': arm(points)
    elif name=='u': cup(points)
    elif name=='g': single_g(points)
    elif name=='g.ss03': double_g(points)
    elif name=='a.cv11': double_a(points)
