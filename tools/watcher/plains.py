"""The March. Painted back to front in 720 x 203 design coordinates.
All terrain is generated here, with weather and daylight applied in scene.js.
"""
import math
import random
import numpy as np
import paint_world as p


def downs():
    # Successive shoulders of chalk downland. The gap under the western pass
    # is deliberately wide so the mill, riders and their shadows read clearly.
    r = random.Random(338)
    p.ENG['horizon'] = p.gy(36)
    for i,(y,hi,lo) in enumerate([
        (28,'#748495','#9eabb1'), (32,'#617784','#92a3a6'),
        (36,'#536c79','#819594'), (41,'#4b646d','#7d9083'),
        (46,'#486951','#8eac70'), (51,'#678549','#a7ad5d')]):
        points=[]
        for x in range(-4,727,3):
            v = (math.sin(x*.021+i*5.1)*2.1 + math.cos(x*.046+i)*.65
                 + math.sin(x*.067+i*2.6)*.5 + r.uniform(-.38,.38))
            points.append((x,y+v))
        depth = y+12 if i < 5 else 206
        p.poly(points+[(725,depth),(-4,depth)], 'peak' if i<4 else 'meadow',
               hi, shade=(hi,lo,(0,1)), tex=.048,tn=p.N_MID)
        if i in (2,4,5):
            for x,h in points:
                if math.sin(x*.054+i*4)+r.random() < .8: continue
                p.ellipse(x,h,r.uniform(2,6),r.uniform(.4,1.5),'forest','#526967' if i>2 else '#788e93',tex=.17)
    # Small coppices and field divisions seen edge-on in the far distance.
    for j in range(170):
        x,y=r.uniform(0,720),r.uniform(42,63)
        w=r.uniform(6,38)
        p.poly([(x,y),(x+w*.5,y-.55),(x+w,y+r.uniform(-1.1,.4)),(x+w*.65,y+.52)],
               'meadow',r.choice(['#597060','#939478','#576962','#7a816a']),hint='-',tex=.14)


def land():
    # Broken light in long bands, with grain perpendicular to the wind.
    X = np.arange(p.IW,dtype=np.float32)[None,:]/(p.FX*p.PX)
    for first in range(0,p.IH,128):
        s=slice(first,min(first+128,p.IH))
        Y = np.arange(first,s.stop,dtype=np.float32)[:,None]/(p.FY*p.PY)
        relief = np.sin(Y*.42+X*.016+1.45*np.sin(X*.027))*.08 + np.sin(Y*.17-X*.037)*.05
        light = .99 + relief*.72 + (p.FBM[s]-.5)*np.clip((Y-28)*.015,.16,.63)
        p.rgb[s]*=light[...,None]
    r=random.Random(863)
    # Unequal strips follow the fall of the land. Gaps are common grazing.
    plots=[
      [(8,59),(99,56),(140,63),(44,69)],
      [(72,74),(143,80),(209,103),(103,95)],
      [(181,52),(212,50),(233,55),(203,58)],
      [(252,54),(320,48),(348,55),(285,62)],
      [(289,63),(352,59),(348,72),(302,68)],
      [(38,100),(119,105),(160,121),(43,116)],
      [(223,80),(264,77),(291,86),(254,90)],
      [(263,94),(305,95),(360,109),(302,110)],
      [(284,114),(370,108),(352,119),(316,122)],
      [(362,89),(428,85),(467,94),(419,102)],
      [(455,89),(498,85),(537,95),(486,101)],
      [(475,107),(558,101),(620,117),(540,119)],
      [(606,90),(663,85),(722,95),(678,99)],
      [(614,104),(692,101),(733,114),(644,115)],
      [(649,121),(732,117),(728,137),(683,131)],
      [(691,54),(740,49),(728,74),(659,78)],
      [(425,145),(493,131),(542,137),(461,156)],
      [(522,128),(551,125),(665,150),(625,158)],
      [(535,169),(637,156),(740,166),(704,183)],
      [(318,143),(360,138),(413,160),(301,156)]]
    saplings=[]
    for i,points in enumerate(plots):
        p.field(points, ['plough','greens','hay','meadow','barley','wheat'],r.randrange(4,10), i%3!=2, 134+i)
        p.hedge(points[2:]+[points[0]], seed=i+120,trees=.045,saplings=saplings)
    for i,line in enumerate([
        [(0,80),(62,77),(120,84)],[(121,61),(170,59),(204,60)],
        [(165,89),(213,93),(245,98)],[(330,85),(392,84),(431,86)],
        [(504,106),(555,102),(598,106),(647,111)],[(654,94),(710,86)],
        [(485,104),(489,110)],[(331,114),(369,112),(389,118)],
        [(276,132),(305,126),(330,130)],[(370,137),(391,139),(412,136)],
        [(449,145),(493,138),(541,141),(584,152)],
        [(597,161),(662,151),(721,162)],[(604,182),(645,179),(732,190)],
        [(537,80),(570,81),(593,78)],[(525,57),(541,54)],
        [(653,69),(673,64),(711,65)]]):
        p.hedge(line,seed=400+i,trees=.12 if i<8 else .055,saplings=saplings)
    # A handful of crooked shelter belts rather than a forest round every field.
    for x,y,h in [(134,101,7),(286,72,4),(337,106,6),(492,121,7),(568,107,5),(621,115,6),(687,153,8),(470,149,7),(645,72,4)]:
        for j in range(r.randrange(2,5)):
            saplings.append((x+j*h*1.36,y+r.uniform(-1,1.5),h*r.uniform(1.2,2.05),
                             r.choice(['oak','poplar','pine']),r.randrange(100000)))
    # Lone standards beside the nearer fields, with room for their silhouettes.
    saplings.extend([(404,156,18,'oak',320),(540,142,16,'poplar',77),
                     (635,172,24,'oak',10),(657,170,20,'poplar',119),
                     (494,185,21,'oak',201)])
    return saplings


def shelter(saplings):
    # Keep trunks off the river and the lanes, but let travellers pass behind leaves.
    avoid = [p.MAT[m] for m in ('road','track','water','stone','bank')]
    for x,y,h,kind,seed in sorted(saplings,key=lambda item:item[1]):
        if not (0 <= x < 720 and 0 <= y < 203):
            continue
        x0,y0 = p.P(x-h*.34,y-1)
        x1,y1 = p.P(x+h*.34,y+1)
        roots = p.mid[max(0,int(y0)):int(y1),max(0,int(x0)):int(x1)]
        if not np.isin(roots,avoid).any():
            p.tree(x,y,h,kind,lean=-.045*h,seed=seed)


def paint():
    import routes, outpost, ridge
    downs()
    saplings = land()
    routes.paint()
    shelter(saplings)
    outpost.paint()
    ridge.paint()
    return p.to_ascii()
