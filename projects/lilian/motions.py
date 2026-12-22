"""视频关键帧及其余动作的侧视姿势示意。"""
from functools import lru_cache
from PySide6.QtGui import QPainter, QPixmap, QColor, QPen, QLinearGradient, QPainterPath
from PySide6.QtCore import Qt, QRectF, QPointF
from widgets import ASSETS, pixlabel, column, txt, CENTER, GRAY
from catalog import MOVES, MACHINE, CABLE


@lru_cache(140)
def diagram(mid, end, size):
    m = MOVES[mid]
    image_path = ASSETS/f'{mid}{int(end)}.jpg'
    if mid in ('curl', 'ez') and image_path.exists():
        image = QPixmap(str(image_path))
        result = image.scaled(size*2, size*2, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        result.setDevicePixelRatio(2)
        return result
    pic = QPixmap(size*2, size*2)
    pic.fill(Qt.transparent)
    q = QPainter(pic)
    q.setRenderHint(QPainter.Antialiasing)
    q.scale(size/110, size/110)
    gray, steel, black, mint = '#75827b', '#3b4944', '#1e3028', '#6a927f'
    def line(a,b,width=5,color=steel):
        pen=QPen(QColor(color),width,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin)
        q.setPen(pen)
        q.drawLine(QPointF(*a),QPointF(*b))
    def ellipse(c,w,h,col):
        q.setPen(Qt.NoPen)
        q.setBrush(QColor(col))
        q.drawEllipse(QPointF(*c),w,h)
    def limb(a,b,w,hot=False,dark=False):
        dx,dy=b[0]-a[0],b[1]-a[1]
        length=max(1,(dx*dx+dy*dy)**.5)
        x,y=dy/length*w/2,-dx/length*w/2
        g=QLinearGradient(a[0]-x,a[1]-y,a[0]+x,a[1]+y)
        colors=['#db6435','#f99a59','#ed7e47','#af4324'] if hot else (
          ['#28372f','#50625a','#39483e','#23342b'] if dark else ['#7f8987','#c8cfca','#abb4b0','#78847f'])
        for offset,color in zip([0,.35,.7,1],colors):
            g.setColorAt(offset,QColor(color))
        q.setPen(QPen(g,w,Qt.SolidLine,Qt.RoundCap))
        q.drawLine(QPointF(*a),QPointF(*b))
    def plate(c, r=18):
        ellipse(c,r,r,black)
        ellipse(c,r*.86,r*.86,steel)
        ellipse(c,r*.62,r*.62,black)
        ellipse(c,r*.24,r*.24,'#c4d2c8')
        ellipse(c,r*.14,r*.14,gray)
    ellipse((110,199),90,5,'#e1e7e0')
    pose=m.pose
    machine=m.gear==MACHINE
    H,K,F,S,E,A,N = (100,113),(102,153),(102,190),(103,59),(108,91),(107,117),(106,35)
    if pose=='squat':
        if end:
            H,K,F,S,E,A,N=(75,148),(124,147),(107,190),(106,98),(98,122),(123,98),(120,76)
        else:
            E,A=(114,85),(121,60)
        if mid=='squat':
            E=(S[0]+28,S[1]+3)
            A=(S[0]+55,S[1]+4)
    elif pose in ['bench','floor','bridge']:
        y=141 if pose=='bench' else 180
        if pose=='bench':
            line((34,158),(134,158),12,mint)
            for x in (45,118):
                line((x,164),(x,195),7)
                line((x-9,196),(x+10,196),4)
            line((35,193),(35,69),5)
            line((35,75),(46,75),5)
        H=(120,y-24 if end and pose=='bridge' else y)
        K,F=(159,y-4 if pose=='bench' else 146),(173,191)
        S,N=(66,y),(39,y-3)
        E,A=((68,y-31),(68,y-62)) if end else ((85,y+12),(85,y-20))
        if pose=='bridge':
            E,A=(94,y),(122,H[1]-5)
    elif pose=='dead' or pose=='bent':
        H,K,F,S,E,A,N=(81,128),(122,148),(107,190),(136,102),(136,134),(136,167),(156,85)
        if end and pose=='dead':
            H,K,F,S,E,A,N=(99,110),(101,150),(103,190),(104,55),(111,87),(116,120),(107,31)
        elif end:
            E,A=(105,99),(109,130)
    elif pose=='pushup':
        y=152 if not end else 124
        H,K,F,S,N=(100,(y+190)//2),(61,181),(26,191),(151,y),(175,y-6)
        E,A=((123,170) if not end else (148,155)),(153,194)
    elif pose=='leg':
        offset=0 if not end else 35
        H,K,F,S,E,A,N=(88-offset,146),(115-offset//2,111+end*16),(149,114),(66-offset,94),(56-offset,125),(81-offset,141),(67-offset,71)
        for a,b in [((18,194),(192,194)),((174,194),(174,93)),((45,194),(61,162)),((174,113),(153,113))]:
            line(a,b,7)
        line((36,165),(130,165),6,gray)
        line((72-offset,157),(112-offset,157),10,mint)
        line((71-offset,152),(52-offset,92),12,mint)
        line((161,89),(155,139),9)
        plate((175,157),18)
    elif pose=='cablecurl':
        E=(109,90)
        A=(127,114) if not end else (129,62)
    else:
        if machine or pose in ['row','pull','extension','triceps'] and mid!='rope':
            H,K,F,S,N=(79,138),(125,143),(131,188),(79,84),(82,60)
            line((40,196),(170,196),6)
            line((83,153),(83,196),9)
            line((64,151),(113,151),11,mint)
            if pose not in ['row','pull']:
                line((64,145),(64,83),11,mint)
            line((184,194),(184,47),9)
            for y in range(125,188,7):
                line((171,y),(195,y),5,black)
        if pose in ['press','row']:
            E,A=((S[0]+27,S[1]+4),(S[0]+58,S[1]+6)) if (pose=='press')==end else ((S[0]-8,S[1]+26),(S[0]+18,S[1]+8))
            if machine:
                line((182,55),A,5)
        elif pose=='extension':
            F=(171,142) if end else (133,188)
            E,A=(79,113),(94,144)
            line(K,F,8)
        elif pose in ['pull','shoulder']:
            if pose=='pull':
                line((184,49),(112,19))
            E,A=((S[0]+14,S[1]-27),(S[0]+23,S[1]-55)) if (pose=='shoulder')==end else ((S[0]+5,S[1]+16),(S[0]+30,S[1]-6))
            if pose=='pull':
                line((112,19),A,2)
        else:
            E=(S[0]-4,S[1]+29)
            A=(S[0]+26,S[1]+22) if not end else (S[0]+8,S[1]+57)
    if m.gear==CABLE:
        high=mid in ('rope','cpress')
        line((199,190),(199,25),6,gray)
        line(A,(199,30 if high else 188),2)
    limb(H,S,27,False,True)
    limb((H[0]+2,H[1]-4),K,20,m.group=='腿部')
    limb(K,F,13)
    line(F,(F[0]+17,F[1]+3),9,black)
    limb(H,(H[0]+(K[0]-H[0])*.35,H[1]+(K[1]-H[1])*.35),23,m.group=='臀部',True)
    limb(S,N,12)
    ellipse(N,11,14,'#a7b0ad')
    ellipse((N[0]+8,N[1]+2),5,7,'#a7b0ad')
    if m.group in ('胸部','背部','肩部'):
        ellipse((S[0]+(8 if m.group=='胸部' else -7),S[1]+5),9,11,'#ed8344')
    limb(S,E,14,m.group.startswith('肱'))
    limb(E,A,10)
    ellipse(A,6,6,'#77817b')
    if mid in ('dead','bench','back','brow','bcurl'):
        plate(S if mid=='back' else A, 21 if mid=='dead' else 17)
    elif m.gear in ('哑铃','壶铃'):
        plate(A,11)
    elif pose=='extension':
        plate(F,10)
    elif machine or m.gear==CABLE:
        ellipse(A,4,4,black)
    q.end()
    pic.setDevicePixelRatio(2)
    return pic


def poses(mid, size=172):
    from widgets import row
    return row(*[(column(pixlabel(diagram(mid,i,size)),txt('顶峰' if i else '起始',13,GRAY,True,align=CENTER),
                gap=5,bg='#f7f9f6',pad=9),1) for i in range(2)])

