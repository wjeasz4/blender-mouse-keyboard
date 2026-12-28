import sys, math, random
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import kit as k
k.reset(); rnd=random.Random(3)
st=[k.mat("stone1","#8f8a80"),k.mat("stone2","#7d786f"),k.mat("stone3","#a09a8c")]
mortar=k.mat("mortar","#5f5b55"); wood=k.mat("wood","#7a4e2e"); wood2=k.mat("wood2","#5c3a22")
roof=[k.mat("roof1","#9c3f32"),k.mat("roof2","#86332a"),k.mat("roof3","#b04c3a")]
glow=k.mat("glow","#ffc96b",emit=2); iron=k.mat("iron","#33363b",rough=.5); moss=k.mat("moss","#5f7a3a")
P=[]
# body: tapered core with stone courses standing proud of it
def R(z): return 1.45-0.35*min(z/4.2,1)
P.append(k.lathe("core",[(1.4,0),(1.05,4.3)],m=mortar,sides=12))
n=11; h=4.2/n; stones=[]
for c in range(n):
    z=c*h
    for i in range(10):
        ang=2*math.pi*(i+0.5*(c%2))/10
        r=R(z+h/2); w=2*math.pi*r/10*rnd.uniform(.86,.95)
        front=abs((ang-1.5*math.pi+math.pi)%(2*math.pi)-math.pi)
        if z<1.75 and front<.42: continue
        s=k.box("s",(w,.3,h*rnd.uniform(.86,.95)),(math.cos(ang)*(r-.08),math.sin(ang)*(r-.08),z+.01),(0,0,math.degrees(ang)+90+rnd.uniform(-2,2)),st[0],bevel=.035)
        stones.append(s)
w=k.join("stones",stones); k.vary(w,st,5); P.append(w)
# plinth
P.append(k.lathe("plinth",[(1.72,0),(1.72,.18),(1.58,.3)],m=st[1],sides=12,bevel=.03))
# door
F=k.arch_outline
P.append(k.frame("frame",F(1.02,1.87),F(.74,1.62),.5,(0,-1.3,.05),m=st[2],bevel=.02))
P.append(k.prism("door",k.arch_outline(.74,1.62),.12,(0,-1.42,.05),m=wood,bevel=.015))
for z in (.45,1.05): P.append(k.box("hinge",(.6,.05,.08),(0,-1.485,z),m=iron,bevel=.01))
P.append(k.box("step",(1.2,.55,.14),(0,-1.75,0),m=st[2],bevel=.04))
# windows
for a in (0,90,180,270):
    z=2.75; r=R(z)+.06; an=math.radians(a-90)
    P.append(k.frame("wf",F(.52,.82),F(.32,.64),.34,(math.cos(an)*r*.98,math.sin(an)*r*.98,z),(0,0,a),st[2],bevel=.02))
    P.append(k.prism("wg",F(.36,.68),.2,(math.cos(an)*(r-.03),math.sin(an)*(r-.03),z),(0,0,a),glow))
# gallery
P.append(k.cyl("deck",1.75,.16,(0,0,4.25),m=wood,sides=12,bevel=.03))
P+=k.ring(k.prism("brace",[(-.0,0),(.12,0),(.62,.62),(.62,.75),(0,.75)],.14,(0,0,3.55),(0,0,-90),wood2,bevel=.02),12,1.0,start=15)
P+=k.ring(k.box("post",(.13,.13,1.35),(0,0,4.38),m=wood2,bevel=.015),12,1.58,start=15)
P+=k.ring(k.box("rail",(.86,.1,.1),(0,0,4.98),m=wood,bevel=.015),12,1.55,start=0)
P+=k.ring(k.box("plank",(.8,.06,.42),(0,0,4.44),m=wood,bevel=.015),12,1.54,start=0)
P.append(k.cyl("cabin",.85,1.3,(0,0,4.38),m=st[1],sides=12))
# roof: overlapping shingle rows on a solid cone
P.append(k.lathe("roofcore",[(1.85,5.6),(1.9,5.7),(.0,7.9)],m=roof[1],sides=12))
sh=[]
for row in range(7):
    f=row/8; z=5.66+2.2*f; r=1.93*(1-f); cnt=max(6,int(18*(1-f*.75)))
    for i in range(cnt):
        an=2*math.pi*(i+.5*(row%2))/cnt
        sh.append(k.box("sh",(2*math.pi*r/cnt*1.02,.07,.42),(math.cos(an)*(r+.03),math.sin(an)*(r+.03),z-.05),(-(40+rnd.uniform(-3,3)),0,math.degrees(an)+90),roof[0],bevel=.015))
s=k.join("shingles",sh); k.vary(s,roof,2); P.append(s)
P.append(k.lathe("finial",[(.5,7.38),(.46,7.46),(.13,7.86),(.17,7.92),(.05,8.0),(.09,8.12),(0,8.45)],m=iron,sides=8))
for i in range(7):
    a=rnd.uniform(0,6.28); s=rnd.uniform(.35,.7)
    P.append(k.blob("rock",(s,s*.8,s*.6),(math.cos(a)*1.85,math.sin(a)*1.85,-.05),(0,0,a*50),moss if i%3==0 else st[i%3],1,.12,i))
o=k.join("Tower",P); k.save("tower.blend"); k.atlas([o],"tower_palette.png"); k.export_fbx("tower.fbx")
