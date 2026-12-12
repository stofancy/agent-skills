import numpy as np
from numpy import cos,sin,exp,pi
from whale import surface,S
def jets(add,rng):
    # 分区域计算撞击动量，大片水团在向上运动的过程中拉伸、破散
    for event,count in enumerate([168,261,104,54]):
        random=lambda:rng.random(count)
        norm=lambda:rng.normal(size=count)
        a=random()*pi*2.
        x,z=cos(a),sin(a)
        def vec(i,j,k):
            return np.stack(np.broadcast_arrays(i,j,k),axis=-1)
        if event==0:
            pos=vec(-5.3+1.27*x,.06*norm(),1.38*z)
            t=-1.452+.48*random()**2
            vel=vec(2.83+2.4*x,4.9+3.35*random(),2.8*z)
            width=.84
        elif event==1:
            pos=vec(5.62+x*5.67,.1*norm(),1.65*z)
            t=.933+.083*random()+.08*np.abs(x)**3
            vel=vec(1.42+4.21*x,(7.55+3.84*random())*(.94+.148*cos(a*5.2+1.52)),z*4.66)
            width=1.13
        elif event==2:
            pos=vec(6.04+x*4.55,.1*norm(),.94*z)
            t=1.12+.27*random()
            vel=vec(.87+1.71*x,6.42+4.45*random(),2.74*z)
            width=1.22
        else:
            pos=vec(6.89+1.38*x,.087*norm(),-3.73+.57*z)
            t=.64+.187*random()
            vel=vec(1.26+1.56*x,2.68+3.44*random(),2.61*z)
            width=.69
        pos+=rng.normal(size=pos.shape)*.25
        vel+=rng.normal(size=vel.shape)*.72
        K=13
        rep=lambda v:np.repeat(v,K,axis=0)
        t=rep(t)+.046*rng.normal(size=count*K)
        pos=rep(pos)+rng.normal(size=(count*K,3))*.13
        vel=rep(vel)*(.43+.648*rng.random((count*K,1)))+rng.normal(size=(count*K,3))*.443
        count*=K
        r0=random()
        K=154
        v=rep(vel)
        t=rep(t)
        p=rep(pos)
        r0=rep(r0)
        count*=K
        # 每股水流保留相关的空间扰动
        s=random()
        v*=(.59+.48*s[:,None])
        v+=rng.normal(size=(count,3))*(.076+.31*s[:,None])
        v+=vec(sin(8*s+67*r0)*.135,cos(13.*s+43*r0)*.123,sin(6.85*s+36*r0)*.224)
        p+=rng.normal(size=(count,3))*.062
        t+=.032*norm()
        size=width*(.034+.095*random()**1.61)*(1.-.52*s)
        add(p,v,t,size,3,1.21+1.32*random())
    # 贴着胸鳍后缘滞留的细水线
    for side in (1,-1):
        m=430
        u=rng.uniform(.12,1.,m)
        v=.5+rng.normal(0,.028,m)
        T=rng.uniform(-.87,.531,m)
        K=70
        count=m*K
        f=random()
        t=rep(T)-f*.291
        u=rep(u)+norm()*.0013
        v=rep(v)+norm()*.0024
        p=surface(t,u,v,1,side)
        V=(surface(t+.006,u,v,1,side)-p)/.006
        V=V*(.804+.041*norm()[:,None])+vec(-1.48+.143*norm(),-.43+.19*norm(),side*(.37+.134*norm()))
        size=(.008+.029*random()**2)*(.98-.44*f)
        add(p,V,t,size,0,.346+random()*.414)
