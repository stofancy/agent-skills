import numpy as np
from numpy import cos,sin,pi,exp,sqrt
from whale import S,surface,frames,meshgrid
from pathlib import Path
import moderngl as gl
def pack(x,y,z):
    return np.stack(np.broadcast_arrays(x,y,z),axis=-1)
def simulate():
    rng=np.random.default_rng(611)
    sets=[]
    def add(P,V,born,rad,kind,duration):
        r=rng.random(len(P))
        sets.append(np.column_stack((P,V,born,rad,kind+0*r,r,duration)).astype('f'))
    # 聚集在各条鳍缘及皮肤的水滴，取离体一刻的局部速度
    for part,side,m in [(0,1,8900),(1,1,4230),(1,-1,2690),(2,1,970),(2,-1,970)]:
        U=lambda:rng.random(m)
        G=lambda:rng.normal(size=m)
        u=U()
        v=U() if not part else np.where(U()<.82,.5*(U()<.72)+.012*G(),U())%1.
        first=(-1.54+.98*u+.624*u**4) if not part else (-1.15+.214*u if part==1 else -.42+.32*U())
        dt=U()**2.56*(.95-first)
        born=first+dt
        pt=surface(born,u,v,part,side)
        vel=(surface(born+.004,u,v,part,side)-pt)/.004
        ok=(pt[:,1]>.027)&(born<.96)
        pt,vel,born,dt=pt[ok],vel[ok],born[ok],dt[ok]
        # 小水束和细小飞沫各自随惯性飞离
        K=9
        repeat=lambda a:np.repeat(a,K,axis=0)
        m=len(born)*K
        dv=rng.normal(size=(m,3))
        offset=rng.normal(size=(len(pt),3))*np.array([.63,.54,.87])
        vel=repeat(vel*(.54+.37*rng.random((len(pt),1)))+offset)
        vel+=dv*(.048+.19*U()[:,None])
        p=repeat(pt)+dv*.011
        t=repeat(born)+G()*.007
        factor=exp(-repeat(dt)*1.52)
        rad=(.005+.019*U()**3.7)*(.57+.69*factor)
        add(p,vel,t,rad,0,.44+.99*U())
        idx=(factor>.6)&(U()<.53)
        add(p[idx],vel[idx],t[idx],(.019+.051*U()[idx]**2)*factor[idx],1,.22+.48*U()[idx])
    # 从入水轮廓和破水处向外抛出的水流
    for event,hits in [(0,485),(1,1020),(2,192)]:
        U=lambda:rng.random(hits)
        G=lambda:rng.normal(size=hits)
        a=U()*2*pi
        u=cos(a)
        v=sin(a)
        if event==0:
            t=-1.47+.93*U()**1.8
            strength=1.-.56*S(-1.2,-.54,t)
            x=-5.4+1.57*u+.26*G()
            z=1.26*v+.22*G()
            up=(4.6+5.34*U()**1.21)*strength
            vx=2.1+u*2.8
            vz=v*3.6
        elif event==1:
            t=.928+.124*U()+.033*G()+.103*np.abs(u)**8
            strength=.89+.12*sin(4.*a)+.085*cos(11*a)
            x=5.86+6.62*u+.36*G()
            z=1.41*v+.23*G()
            up=(5.38+7.88*U()**1.3)*strength*(.86+.265*sin(5*a+2.1))
            vx=1.32+u*4.18
            vz=v*5.32
        else:
            t=1.192+.246*U()
            x=6.83+u*1.27
            z=1.5+v*.85
            up=3.5+4.74*U()
            vx=1.86+u*3.2
            vz=v*2.6
        V=pack(vx+.81*G(),up,vz+.939*G())
        P=pack(x,-.04+.08*G(),z)
        for kind,K in [(1,153),(0,113),(2,4)]:
            rep=lambda a:np.repeat(a,K,axis=0)
            M=hits*K
            r=lambda:rng.random(M)
            g=lambda:rng.normal(size=M)
            speed=r()
            if kind==1:
                amount=.14+.834*speed
                size=(.032+.109*r()**1.9)*(1.24-.64*speed)
                duration=.66+1.82*r()
                vel=rep(V)*amount[:,None]+.19*rng.normal(size=(M,3))
                born=rep(t)+.054*g()
            if kind==0:
                amount=.48+.66*speed
                size=.004+.024*r()**2.9
                duration=1.1+1.48*r()
                vel=rep(V)*amount[:,None]+.624*rng.normal(size=(M,3))
                born=rep(t)+.042*g()
            if kind==2:
                size=(.21+.89*r())*(1. if event==1 else .75)
                vel=rep(V)*(.26+.53*speed[:,None])+rng.normal(size=(M,3))
                duration=(1.16+3.71*r())*(1. if event==1 else .65)
                born=rep(t)+.234*r()
            pos=rep(P)+.106*rng.normal(size=(M,3))
            add(pos,vel,born,size,kind,duration)
    from jets import jets
    jets(add,rng)
    return np.concatenate(sets)
class Spray:
    def __init__(self,C,common,read):
        root=Path(__file__).resolve().parent
        raw=root/"spray.bin"
        if not raw.exists() or raw.stat().st_mtime<max((root/f).stat().st_mtime for f in ("spray.py","whale.py","jets.py")):
            points=simulate()
            order=np.array([3,1,2,0])[points[:,8].astype(int)]
            points=points[np.argsort(order)].copy()
            points.tofile(raw)
        code=C.program(vertex_shader=common+read("foamvert"),fragment_shader=common+read("foamfrag"))
        y,x,idx=meshgrid(94,680)
        layer=C.program(vertex_shader=common+read("splash"),fragment_shader=common+read("splashfrag"))
        self.crown=C.vertex_array(layer,[(C.buffer(np.stack([x,y],-1).astype('f')),'2f','grid')],C.buffer(idx.astype('u4')))
        self.vao=C.vertex_array(code,[(C.buffer(raw.read_bytes()),'3f 3f 4f 1f','start','vel','props','life')])
    def draw(self,r,data):
        q=data['q']
        if q<-1.61 or q>6.41:return
        C=r.C
        C.enable(gl.BLEND|gl.PROGRAM_POINT_SIZE)
        C.blend_func=gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA
        r.target3d.depth_mask=False
        for i,birth in [(3,-.89),(0,-1.49),(2,1.1),(1,.80)]:
            if birth<q<birth+2.5:
                r.bind(self.crown,**data,mode=i)
                self.crown.render()
        r.bind(self.vao,**data,screenH=float(r.wh[1]))
        self.vao.render(mode=gl.POINTS)
        r.target3d.depth_mask=True
        C.disable(gl.BLEND)
