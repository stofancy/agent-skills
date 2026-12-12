import numpy as np
from scipy.fft import ifft2
import moderngl as gl
class Swell:
    def __init__(self,ctx,seed,L,lo,hi,sd,angle,chop,N=256):
        rng=np.random.default_rng(seed)
        self.N=N
        k=np.fft.fftfreq(N)*2*np.pi*N/L
        x,z=np.meshgrid(k,k)
        r=np.maximum(np.hypot(x,z),1e-7)
        d=(x*np.cos(angle)+z*np.sin(angle))/r
        e=(.13+abs(d)**3.1)*np.where(d<0,.084,1.)
        a=np.sqrt(e*np.exp(-(2*np.pi/hi/r)**4-(r*lo/2/np.pi)**4)/r**3.84)
        a*=sd*N*N/np.sqrt(np.sum(a*a))
        h=(rng.normal(size=r.shape)+1j*rng.normal(size=r.shape))*a
        omega=np.sqrt(r*(9.81+.000074*r*r))
        self.w=omega.astype('f')
        self.a=(np.array([chop*1j*x/r,1+0*r,chop*1j*z/r,chop*r,1j*x,1j*z,-chop*x*z/r,-chop*x*x/r])*h).astype('F')
        self.disp=ctx.texture((N,N),4,dtype="f4")
        self.slopes=ctx.texture((N,N),4,dtype="f4")
        for tex in (self.disp,self.slopes):
            tex.filter=(gl.LINEAR_MIPMAP_LINEAR,gl.LINEAR)
    def tick(self,t):
        p=self.w*np.float32(-t)
        data=ifft2(self.a*(np.cos(p)+1j*np.sin(p)),workers=4,overwrite_x=True).real
        self.disp.write(data[0:4].transpose(1,2,0).copy())
        self.slopes.write(data[4:8].transpose(1,2,0).copy())
        self.disp.build_mipmaps()
        self.slopes.build_mipmaps()
def sea(ctx):
    return [Swell(ctx,372,148,3.1,35,.231,.71,1.26),Swell(ctx,50,26,.62,4.9,.051,.94,1.18),
        Swell(ctx,122,4.5,.119,.91,.0083,.39,1.13),Swell(ctx,76,.76,.019,.16,.00124,1.08,.86)]
