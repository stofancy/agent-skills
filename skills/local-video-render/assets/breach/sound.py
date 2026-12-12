import sys
from pathlib import Path
import numpy as np
from scipy import signal
from scipy.io import wavfile
from whale import S
fs=48000
rng=np.random.default_rng(826)
t=np.arange(fs*16)/fs
n=len(t)
out=np.zeros((n,2))
def stdnoise(lo,hi):
    a=signal.sosfilt(signal.butter(2,[lo,hi],btype='bandpass',fs=fs,output='sos'),rng.standard_normal(n))
    return a/a.std()
def movement(f):
    return np.interp(t,np.arange(0,17.,1/f),rng.standard_normal(17*f))
def burst(start,at,dec):
    u=np.maximum(0.,t-start)
    return (1.-np.exp(-u/at))*np.exp(-u/dec)
def bed(lo,hi,amp,width=.6,pan=0.,texture=.13):
    mono=stdnoise(lo,hi)
    for i,sg in enumerate([-1.,1.]):
        a=stdnoise(lo,hi)
        out[:,i]+=(mono*np.sqrt(1.-width*width)+width*a)*amp*(1.+pan*sg)*np.clip(1.+texture*movement(12),.41,1.8)
# 海面环境与近处的小碎浪
slow=S(4.8,6.08,t)*(1.-S(8.8,10.1,t))
amb=1.-.68*slow
surf=.68+.15*np.sin(2.3*t+.8)+.12*np.sin(4.29*t)+.093*movement(3)
bed(36,108,.047*(1.-.33*slow),.39)
bed(106,370,.034*amb*(.81+.14*movement(3)),.62)
bed(325,1390,.024*amb*surf,.83)
bed(1540,6400,.0115*amb*surf,.86)
bed(4200,10900,.0038*amb,.91)
for when,gain,pan in [(-.22,.72,.34),(.48,.89,-.34),(1.41,.61,.28),(2.65,.77,-.38),(3.43,.52,.16),(12.9,.64,.25),(14.38,.88,-.42)]:
    a=burst(when,.23,.66)*gain
    bed(193,880,.038*a,.7,pan)
    bed(1127,6508,.024*a,.83,pan,.28)
# 上浮、冲出水面与落水
bed(30,84,.079*S(1.76,4.51,t)*(1.-S(4.51,5.95,t)),.21,-.079)
bed(55,164,.075*burst(3.81,.46,.83),.38)
for start,factor in [(4.397,.62),(10.09,1.)]:
    bed(27,78,.36*factor*burst(start,.038,.54),.12,texture=.064)
    bed(54,190,.223*factor*burst(start+.021,.062,.675),.39,texture=.15)
    bed(150,518,.176*factor*burst(start+.051,.072,.73),.56,.08)
    bed(490,2160,.107*factor*burst(start+.091,.139,.799),.68,-.06)
    bed(1695,6500,.059*factor*burst(start+.127,.179,.982),.82,-.027)
    dt=np.maximum(0.,t-start)
    out+=((.205*factor*burst(start,.022,.22))*np.sin(2*np.pi*(32.*dt+3.9*(1.-np.exp(-dt*9.)))))[:,None]
for start,gain,pan in [(4.53,.78,-.08),(4.94,.59,-.29),(9.84,.33,.17),(10.148,1.1,.24),(10.257,1.,-.29),(10.42,.59,.085),(11.31,.52,-.24),(11.89,.64,.35)]:
    bed(59,285,gain*.143*burst(start,.015,.224),.39,pan)
    bed(266,1580,gain*.069*burst(start+.036,.022,.245),.66,pan)
    bed(2385,7940,gain*.034*burst(start+.014,.046,.427),.81,pan)
bed(46,143,.053*slow,.45)
bed(333,873,.015*slow,.87,-.14)
bed(55,370,.109*burst(10.76,.49,1.76),.68)
bed(654,2690,.069*burst(10.97,.265,1.355),.77)
bed(3150,8460,.036*burst(11.01,.36,1.61),.88)
# 水珠和气泡的短促共振
def bubbles(count,lo,hi,gain):
    for _ in range(count):
        time=rng.uniform(lo,hi)
        pitch=rng.uniform(535,4820)*(1.-.63*slow[round(time*fs)])
        life=.0068*(1460./pitch)**.75
        ix=round(fs*time)
        x=np.arange(min(n-ix,int(6*life*fs)))/fs
        a=(1.-np.exp(-x*5300))*np.exp(-x/life)
        y=np.sin(2*np.pi*pitch*x*(1.+.23*x/life)+rng.uniform(0,6.283))*a
        level=gain*rng.random()**3.2
        pan=rng.uniform(-.91,.91)
        out[ix:ix+len(y)] += y[:,None]*level*np.array([[1.-pan,1.+pan]])
for params in [(1580,.02,4.1,.014),(1880,4.39,5.67,.038),(296,5.74,9.65,.013),(2310,9.99,12.65,.03),(1782,12.2,15.96,.017)]:
    bubbles(*params)
out=signal.sosfilt(signal.butter(2,24,btype='highpass',fs=fs,output='sos'),out,axis=0)
out*=((.91+.09*S(0,.58,t))*S(0,.13,t)*(1.-S(15.37,16.,t)))[:,None]
out=.87*np.tanh(out*.98)
target=Path(sys.argv[1])
if target.exists():
    raise FileExistsError(target)
wavfile.write(target,fs,(out*32767.).astype('int16'))
print('peak dBFS',20*np.log10(np.max(np.abs(out))))
print('rms dBFS',np.round(10*np.log10((out.reshape(16,-1)**2).mean(axis=1)),1))
