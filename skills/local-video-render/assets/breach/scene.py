import moderngl as gl
import numpy as np
from pathlib import Path
ROOT=Path(__file__).resolve().parent
from whale import Whale,clock,origin,S,meshgrid
from ocean import sea

def camera(q):
    follow=5.4*q-5.4*(max(q-.59,0.)**2/2. if q<=1.59 else q-1.09)
    x=follow+7.72*(1.-S(-6.36,-2.36,q))+2.54*S(-4.18,-1.7,q)*(1-S(-1.56,-.17,q))+.245*max(0.,q-1.18)
    height=.687+1.83*S(-5.71,-3.1,q)-1.68*S(-2.66,-1.34,q)+.43*S(-1.19,-.17,q)-.24*S(.75,1.89,q)+.082*np.sin(q*2.26+.6)
    z=9.42+3.64*S(-3.24,-.36,q)+.76*S(.48,1.72,q)-.18*max(0,q-2.)
    pitch=-.062-.248*S(-5.56,-3.37,q)+.263*S(-2.62,-1.35,q)+.352*S(-1.45,-.11,q)-.273*S(.25,1.31,q)+.103*S(1.17,2.17,q)-.187*S(2.14,4.97,q)
    return (x,height,z),pitch,.47-.012*S(-2.19,.04,q)+.022*S(.38,1.49,q)
def read(s):return (ROOT/(s+'.glsl')).read_text(encoding="utf8")+'\n'
common=read('base')
quadvert="""out vec2 uv;
void main(){uv=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(uv*2.-1.,.99999,1.);}"""
class Scene:
    def __init__(self,width,height):
        self.wh=width,height
        self.aspect=width/height
        C=self.C=gl.create_standalone_context(require=430)
        print(C.info['GL_RENDERER'],self.wh,flush=True)
        self.tex={}
        rng=np.random.default_rng(175)
        self.tex['rnd']=C.texture((512,512),1,rng.integers(0,256,(512,512),dtype=np.uint8))
        self.tex['volume']=C.texture3d((128,128,128),1,rng.integers(0,256,(128,128,128),dtype=np.uint8))
        self.tex['skytex']=sky=C.texture((3072,1536),4,dtype='f2')
        sky.repeat_x=sky.repeat_y=False
        if (ROOT/"sky.raw").exists() and (ROOT/"sky.raw").stat().st_mtime>max((ROOT/(x+".glsl")).stat().st_mtime for x in ('base','cloud')) and (ROOT/'sky.raw').stat().st_mtime>Path(__file__).stat().st_mtime:
            sky.write((ROOT/"sky.raw").read_bytes())
        else:
            target=C.framebuffer([sky])
            target.use()
            shader=self.quad(read("cloud"))
            self.bind(shader)
            shader.render(vertices=3)
            (ROOT/"sky.raw").write_bytes(sky.read())
        sky.build_mipmaps()
        self.sky=self.quad('in vec2 uv;out vec4 frag;void main(){frag=vec4(sky(look(uv*2.-1.),0.),1.);}')
        self.wave=sea(C)
        for i,w in enumerate(self.wave):
            self.tex['sea'+str(i)]=w.disp
            self.tex['slope'+str(i)]=w.slopes
        self.under=self.target('under',(1024,768))
        self.refl=self.target('refl',(1024,640))
        self.target3d=self.target('scene',self.wh)
        self.output=C.framebuffer([C.texture(self.wh,4)])
        self.final=self.target("acc",self.wh)
        self.out=self.quad("""uniform sampler2D acc;uniform float wt;
in vec2 uv;out vec4 frag;
void main(){
    vec3 c=textureLod(acc,vec2(uv.x,1.-uv.y),0.).rgb*wt;
    c+=.0035*(n(gl_FragCoord.xy)-.5);
    frag=vec4(c,1.);
}""")
        self.post=self.quad(read("post"))
        self.animal=Whale()
        ps=C.program(vertex_shader=common+read("animal"),fragment_shader=common+read("skin"))
        self.buf=C.buffer(reserve=self.animal.count*44,dynamic=True)
        self.whale=C.vertex_array(ps,[(self.buf,'3f 3f 4f 1f','pos','normal','attrs','bumps')],C.buffer(self.animal.indices))
        y,x,idx=meshgrid(480,840)
        coords=np.stack([x,y],-1).astype('f')
        pw=C.program(vertex_shader=common+read('wake')+read('waves'),fragment_shader=common+read('wake')+read('water'))
        self.ocean=C.vertex_array(pw,[(C.buffer(coords),'2f','grid')],C.buffer(idx.astype('u4')))
        from spray import Spray
        self.fx=Spray(C,common,read)
    def target(self,name,wh):
        c=self.C
        t=self.tex[name]=c.texture(wh,4,dtype="f2")
        t.repeat_x=t.repeat_y=False
        return c.framebuffer([t],c.depth_renderbuffer(wh))
    def quad(self,frag):
        p=self.C.program(vertex_shader=common+quadvert,fragment_shader=common+frag)
        return self.C.vertex_array(p,[])
    def bind(self,obj,**data):
        prog=obj.program
        for i,(name,tex) in enumerate(self.tex.items()):
            if name in prog:
                tex.use(i)
                prog[name]=i
        for k,v in data.items():
            if k in prog:prog[k]=v
    def draw(self,t,jitter):
        q=clock(t)
        cam,pitch,fov=camera(q)
        C=self.C
        data=dict(jitter=jitter,cam=tuple(cam),core=tuple(origin(q)),pitch=pitch,fovy=fov,q=q,aspect=self.aspect)
        for w in self.wave:w.tick(q)
        active=q<1.99
        if active:self.buf.write(self.animal.vertices(q))
        C.enable_only(gl.DEPTH_TEST)
        for m,target,name in [(1,self.under,'under'),(2,self.refl,'refl')]:
            target.use()
            target.clear()
            if active and (m==1 or q>-1.63):
                self.bind(self.whale,**data,mode=m)
                self.whale.render()
            self.tex[name].build_mipmaps()
        self.target3d.use()
        self.target3d.clear()
        C.disable(gl.DEPTH_TEST)
        self.bind(self.sky,**data)
        self.sky.render(vertices=3)
        C.enable(gl.DEPTH_TEST)
        self.bind(self.ocean,**data)
        self.ocean.render()
        if active and q>-1.7:
            self.bind(self.whale,**data,mode=0)
            self.whale.render()
        if self.fx:self.fx.draw(self,data)
        C.disable(gl.DEPTH_TEST)
        self.tex['scene'].build_mipmaps()
        self.final.use()
        C.enable(gl.BLEND)
        C.blend_func=gl.ONE,gl.ONE
        self.bind(self.post,seed=t,**data)
        self.post.render(vertices=3)
        C.disable(gl.BLEND)
    def frame(self,t,dt,samples):
        # 以同一个曝光中心为准，时间采样和像素偏移共用相同的子帧。
        self.final.use()
        self.final.clear()
        for j in range(samples):
            x=(j+.5)/samples-.5
            y=((j*.61803398875+.5)%1.)-.5
            self.draw(t+.459*x*dt,(2*x/self.wh[0],2*y/self.wh[1]))
        self.output.use()
        self.tex["acc"].use(0)
        self.out.program["acc"]=0
        self.out.program["wt"]=1./samples
        self.out.render(vertices=3)
        return self.output.read(components=3,alignment=1)
