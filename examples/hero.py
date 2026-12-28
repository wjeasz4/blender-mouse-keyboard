import sys; import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import kit as k, rig as g
k.reset(); a=g.humanoid("Hero",1.6,leg=.42,head=.24,shoulder_width=.46,hip_width=.2)
skin=k.mat("skin","#e0a47e"); tun=k.mat("tunic","#3f6f8f"); tun2=k.mat("tunic2","#335a75"); pant=k.mat("pants","#5b4a3c"); boot=k.mat("boot","#3a2a20"); hair=k.mat("hair","#4a2d1c"); belt=k.mat("belt","#2c2018"); gold=k.mat("gold","#d9a441"); eye=k.mat("eye","#1c1c22")
p=lambda b,t=0:g.at(a,b,t); P={}
def add(b,*o): P.setdefault(b,[]).extend(o)
h=p("hips").z; c=p("chest").z; n=p("neck").z; hd=p("head").z
add("hips",k.box("pelvis",(.34,.24,.2),(0,0,h-.08),m=tun2,bevel=.04,taper=.92),k.box("belt",(.35,.25,.06),(0,0,h+.09),m=belt,bevel=.015),k.box("buckle",(.08,.03,.07),(0,-.125,h+.085),m=gold,bevel=.01))
add("spine",k.box("belly",(.32,.22,c-h+.02),(0,0,h+.08),m=tun,bevel=.04,taper=1.08))
add("chest",k.box("torso",(.38,.26,n-c+.04),(0,0,c-.03),m=tun,bevel=.06,taper=1.08),k.box("collar",(.2,.2,.06),(0,0,n-.02),m=tun2,bevel=.02))
add("neck",k.cyl("neck",.065,.1,(0,0,n-.02),m=skin,sides=8))
H=1.6-hd
add("head",k.box("skull",(.34,.32,H),(0,-.01,hd-.01),m=skin,bevel=.08,segs=2),k.box("hairtop",(.38,.37,H*.42),(0,.015,hd+H*.66),m=hair,bevel=.07,segs=2),k.box("hairback",(.37,.13,H*.62),(0,.13,hd+H*.2),m=hair,bevel=.04),k.box("fringe",(.2,.05,.1),(-.07,-.165,hd+H*.62),(4,0,12),hair,bevel=.02),k.box("nose",(.045,.05,.05),(0,-.185,hd+H*.33),m=skin,bevel=.012))
for s,x in g.SIDES:
    add("head",k.box("eye",(.04,.02,.065),(.08*x,-.168,hd+H*.42),m=eye,bevel=.006),k.box("ear",(.04,.07,.08),(.175*x,0,hd+H*.34),m=skin,bevel=.012))
    u,e,w,f=p("upper_arm."+s),p("forearm."+s),p("hand."+s),p("hand."+s,1)
    add("upper_arm."+s,k.tube("ua",[u+(u-e)*.1,e+(e-u)*.08],.07,tun,8,.06),k.box("sh",(.16,.17,.13),(u.x,u.y,u.z-.07),(0,-8*x,0),tun2,bevel=.045))
    add("forearm."+s,k.tube("fa",[e+(e-w)*.1,w],.058,skin,8,.048),k.tube("cuff",[e+(w-e)*.55,e+(w-e)*.96],.062,boot,8))
    add("hand."+s,k.box("hand",(.08,.1,.12),(f.x,f.y,f.z-.04),m=skin,bevel=.025))
    t,kn,an=p("thigh."+s),p("shin."+s),p("foot."+s)
    add("thigh."+s,k.tube("th",[t+(t-kn)*.05,kn+(kn-t)*.1],.092,pant,8,.075))
    add("shin."+s,k.tube("shn",[kn+(kn-an)*.1,an],.075,pant,8,.06),k.tube("bootleg",[kn+(an-kn)*.45,kn+(an-kn)*.96],.085,boot,8,.075))
    add("foot."+s,k.box("foot",(.13,.27,.1),(an.x,-.06,0),m=boot,bevel=.03))
b=g.bind_parts(a,P,"HeroBody")
acts=[g.walk(a),g.walk(a,"Run",frames=20,stance=.36,lift=.16,lean=12,arm_swing=45,elbow=80),g.idle(a)]
rest={"hips@loc":(0,0,-.03),"upper_arm.L":(-10,0,0),"upper_arm.R":(-10,0,0),"forearm.L":(-35,0,0),"forearm.R":(-35,0,0)}
stance={"ik_foot.L@loc":(.02,-.16,0),"ik_foot.R@loc":(-.03,.16,0)}
acts.append(g.clip(a,"Attack",{1:{**rest,**stance},
 9:{**stance,"hips@loc":(0,.05,-.07),"hips":(0,0,-18),"spine":(-4,0,-14),"chest":(-8,0,-20),"head":(6,0,42),"upper_arm.R":(-165,0,-10),"forearm.R":(-60,0,0),"upper_arm.L":(-50,0,0),"forearm.L":(-50,0,0)},
 12:{**stance,"hips@loc":(0,-.07,-.1),"hips":(8,0,16),"spine":(10,0,14),"chest":(14,0,18),"head":(-14,0,-36),"upper_arm.R":(-45,0,15),"forearm.R":(-12,0,0),"upper_arm.L":(30,0,0),"forearm.L":(-50,0,0)},
 16:{**stance,"hips@loc":(0,-.075,-.11),"hips":(9,0,19),"spine":(11,0,16),"chest":(16,0,20),"head":(-15,0,-40),"upper_arm.R":(-25,0,20),"forearm.R":(-14,0,0),"upper_arm.L":(35,0,0),"forearm.L":(-55,0,0)},
 26:{**rest,**stance}},delay={"head":1,"forearm.R":1,"hand.R":2}))
for x in acts: g.check(a,x)
k.save("hero.blend"); k.atlas([b],"hero_palette.png"); k.export_fbx("hero.fbx")
