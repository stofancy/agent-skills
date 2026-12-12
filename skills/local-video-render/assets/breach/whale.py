import numpy as np
from numpy import sin,cos,exp,pi,sqrt,maximum,minimum
def S(a,b,x):
    y=np.clip((x-a)/(b-a),0,1)
    return y*y*(3-2*y)
def clock(t):
    x=t-7.5
    a=abs(x)
    u=np.clip((a-1.52)/.94,0,1)
    return float(np.sign(x)*(.175*a+.825*(max(0,a-2.46)+.94*u**3*(1-.5*u))))
def origin(q):
    x=5.4*q
    y0=-5.3+3.18*S(-5.95,-3.37,q)-4.60*S(-3.35,-1.78,q)
    y=y0+(5.32+.34*S(-1.2,0.,q)*(1-S(0.,1.18,q))-4.905*q*q-y0)*S(-1.71,-1.4,q)
    return np.stack(np.broadcast_arrays(x,y,0.),-1)
def pose(q):
    return (.016+1.12*S(-3.47,-1.34,q)-.666*S(-1.39,.35,q)-.57*S(-.42,1.28,q),
      .05+.86*S(-1.48,.04,q)-.72*S(.24,1.12,q),
      -.26+.69*S(-1.49,.24,q)+.95*S(.12,1.35,q),.077+.035*S(-1.2,.05,q))
def frames(q,s):
    a,b,r,yaw=pose(q)
    w=(.425-s)*14.25
    k=b/14.25
    t=a-k*w
    H=np.stack(np.broadcast_arrays(cos(yaw),np.zeros_like(yaw),sin(yaw)),-1)
    L=np.stack(np.broadcast_arrays(-sin(yaw),np.zeros_like(yaw),cos(yaw)),-1)
    V=np.array([0.,1.,0.])
    def mul(x,y):return np.asarray(x)[...,None]*y
    p=origin(q)+mul((sin(a)-sin(t))/k,H)+mul((cos(t)-cos(a))/k,V)
    tangent=mul(cos(t),H)+mul(sin(t),V)
    up=mul(-sin(t),H)+mul(cos(t),V)
    r=r-(r*.29+.05)*S(.42,.97,s)
    D=mul(cos(r),up)-mul(sin(r),L)
    R=mul(sin(r),up)+mul(cos(r),L)
    wag=(.75*(1.-S(-1.6,-.46,q))+.12)*sin(q*4.7-4.*s+.6)
    p=p+mul(S(.58,1.,s)*(wag+.29*S(-.8,.115,q)*(1-S(.15,.86,q))),D)
    return p,tangent,D,R
def meshgrid(n,m):
    y,x=np.mgrid[0:n+1,0:m+1]
    idx=(y[:-1,:-1]*(m+1)+x[:-1,:-1]).flatten()[:,None]
    return y/n,x/m,(idx+np.array([0,m+1,1,1,m+1,m+2])).flatten()
def local(u,v,part,side,q):
    phi=2*pi*v
    h=cos(phi)
    z=sin(phi)
    effect=np.zeros_like(u)
    if part==0:
        s=u
        width=(1.44+.13*S(.08,.31,s))*(1-.91*S(.329,1.035,s))*sqrt(1-maximum(0,1-s/.179)**2)
        ht=(.475+1.024*S(.015,.35,s))*(1-.85*S(.39,1.035,s))*sqrt(1-exp(-s*45))
        ht*=1-.42*S(.934,1.01,s)
        lip=.22-.45*S(0,.258,s)
        d=h-lip
        ridge=(.059*exp(-((d+.078)/.061)**2)-.035*exp(-(d/.032)**2))*(1-S(.214,.264,s))
        folds=(.5+.5*cos((v-.5)*2*pi*39+2.*sin((v-.5)*2*pi)*S(.26,.6,s)))**4
        ridge-=.018*folds*(1-S(-.32,-.05,d))*(1-S(.43,.62,s))
        for j,(line,rate) in enumerate([(0,29),(.105,32),(.194,39),(.313,36)]):
            theta=minimum(v,1-v)-line-.005*sin(164*s+j)
            m=(s*rate+.28*sin(46*s+3*j)+.357*j)%1.-.5
            effect+=exp(-(m/.213)**2-(theta/.012)**2)
        effect*=(1-S(.138,.241,s))*S(.002,.02,s)
        shoulder=exp(-((s-.342)/.059)**2-((h+.272)/.324)**2)
        ridge=(ridge+.094*effect+.136*shoulder)*S(0,.016,s)
        x=np.zeros_like(s)
        y=(ht+ridge)*h+.234*(1-S(0,.23,s))+.11*S(.48,.65,s)*(1-S(.65,.74,s))*S(.42,1,h)
        zz=(width+ridge)*z
    elif part==1:
        s=np.full_like(u,.338)
        m=sqrt(maximum(.0,1-u**3.2))
        scallop=.062*cos(2*pi*(u*9+.24*sin(13*u)))*S(.22,.91,h)*S(.01,.21,u)
        chord=(.743-.199*S(.01,.26,u)+.184*sin(pi*u)-.237*u+scallop)*m
        x=-.35*u-2.00*u*u+.235*sin(pi*u)+h*chord
        span=3.75+.37*S(-1.30,-.12,q)
        bend=-1.65+1.8*S(-1.28,.10,q)-1.4*S(.02,1.24,q)
        x-=1.06*u*(1-S(-1.26,-.12,q))
        y=-.35-.32*sin(pi*u)+(.16+side*.014+.287*(1-S(.0,.293,u)))*z*m*(1+.22*h)+bend*u+side*1.46*u*S(-1.14,-.07,q)*(1-S(.3,1.05,q))
        zz=side*(1.10+span*u+.04*h)
    elif part==2:
        s=np.full_like(u,.959)
        leading=.81-2.17*u**1.65
        back=-.966-.62*(1-exp(-19*u))+.22*u**3+.031*sin(65*u)*(1-u)
        x=(leading+back)*.5+h*(leading-back)*.5
        y=.252*z*sqrt(1-u)+.27*u*u+.14*x*sin(q*4-2.4)
        zz=side*u*2.57
    else:
        s=np.full_like(u,.662)
        x=-.78*u**1.9+(.898*(1-u)**2.3+.115*sqrt(1-u))*h
        y=.82+1.07*u-.10*u**6
        zz=.174*z*(1-u)**1.24
    return s,x,y,zz,effect
def surface(q,u,v,part,side):
    s,x,y,z,e=local(u,v,part,side,q)
    p,t,d,r=frames(q,s)
    return p+x[...,None]*t+y[...,None]*d+z[...,None]*r
class Whale:
    def __init__(self):
        self.parts=[]
        offset=0
        triangles=[]
        for part,side,n,m in [(0,1,320,224),(1,1,115,48),(1,-1,115,48),(2,1,96,32),(2,-1,96,32),(3,1,39,28)]:
            u,v,idx=meshgrid(n,m)
            s,x,y,z,e=local(u,v,part,side,0.)
            data=np.zeros((n+1,m+1,11),dtype='f')
            data[:,:,6:]=np.stack([u,v,0*u+part,0*u+side,e],axis=-1)
            self.parts.append((data,u,v,part,side,(s,x,y,z)))
            triangles.append(idx+offset)
            offset+=u.size
        self.indices=np.concatenate(triangles).astype('u4')
        self.count=offset
    def vertices(self,q):
        arrays=[]
        for data,u,v,part,side,loc in self.parts:
            if part==0:
                s,x,y,z=loc
            else:s,x,y,z,_=local(u,v,part,side,q)
            P,T,D,R=frames(q,s[:,:1])
            f=P+x[:,:,None]*T+y[:,:,None]*D+z[:,:,None]*R
            du=np.gradient(f,axis=0)
            dv=np.gradient(f,axis=1)
            dv[:,0]=dv[:,-1]=(f[:,1]-f[:,-2])*.5
            norm=np.cross(du,dv)
            norm[0]=norm[1]
            norm[-1]=norm[-2]
            data[:,:,:3]=f
            data[:,:,3:6]=norm/np.maximum(1e-9,np.linalg.norm(norm,axis=2,keepdims=True))
            arrays.append(data.reshape(-1,11))
        return np.concatenate(arrays)
