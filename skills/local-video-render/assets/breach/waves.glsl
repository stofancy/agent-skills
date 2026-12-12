in vec2 grid;
out vec3 W;
out vec2 P,impact;
out float lod;
void main(){
    float d=.235*exp(grid.y*8.62);
    vec2 p=vec2(cam.x+(grid.x*2.-1.)*(d*1.41+1.62),cam.z-d);
    vec2 w=totalWake(p);
    lod=max(0.,log2(d*.0032*256.));
    vec4 a=textureLod(sea0,p/148.,max(0.,lod-6.7));
    vec4 b=textureLod(sea1,p/26.,max(0.,lod-4.25));
    vec4 c=textureLod(sea2,p/4.5,max(0.,lod-2.));
    vec3 pos=vec3(p.x,w.x,p.y)+(a.xyz+b.xyz+c.xyz)*(1.-sn(145.,530.,d));
    W=pos;P=p;impact=w;
    gl_Position=project(pos);
}
