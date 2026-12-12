#version 430
const float pi=3.14159265;
const vec3 sun=normalize(vec3(.47,.306,-1.));
const vec3 gold=vec3(1.,.617,.31);
const vec3 fog=vec3(.60,.77,.86);
uniform vec3 cam,core;
uniform vec2 jitter;
uniform float pitch,fovy,aspect,q;
uniform sampler2D rnd,skytex,under,refl,sea0,sea1,sea2,sea3,slope0,slope1,slope2,slope3;
uniform sampler3D volume;
uniform int mode;
float sat(float x){return clamp(x,0.,1.);}
float sq(float x){return x*x;}
float sn(float a,float b,float p){float t=sat((p-a)/(b-a));return t*t*(3.-2.*t);}
float n(vec2 p){return textureLod(rnd,p/512.,0.).r;}
float n3(vec3 p){return textureLod(volume,p/128.,0.).x;}
const mat2 rot=mat2(.8,-.6,.6,.8);
float fbm(vec2 p){
    float t=.48*n(p);p=rot*p*2.097;
    t+=.253*n(p);p=rot*p*2.15;
    t+=.14*n(p);p=rot*p*2.072;
    t+=.084*n(p);p=rot*p*2.183;
    return t+.043*n(p);
}
vec4 project(vec3 p){
    vec3 d=p-cam;
    float w=-cos(pitch)*d.z+sin(pitch)*d.y;
    return vec4(d.x/(fovy*aspect)+jitter.x*w,(d.y*cos(pitch)+d.z*sin(pitch))/fovy+jitter.y*w,w*1.00012-.14,w);
}
vec3 look(vec2 ndc){
    vec2 v=(ndc-jitter)*fovy*vec2(aspect,1.);
    return normalize(vec3(v.x,cos(pitch)*v.y+sin(pitch),sin(pitch)*v.y-cos(pitch)));
}
vec3 baseSky(vec3 v){
    float h=max(0.,v.y),cs=max(0.,dot(v,sun));
    vec3 blue=mix(vec3(.591,.752,.821),vec3(.041,.127,.248),1.-exp(-h*3.4));
    return blue+vec3(.312,.224,.153)*pow(cs,5.)+vec3(1.02,.681,.382)*pow(cs,36.)+gold*.35*exp(-abs(h)*6.);
}
vec3 sky(vec3 d,float lod){
    vec2 t=d.xy/max(.01,-d.z);
    vec2 uv=(t+vec2(1.70,.17))/vec2(3.4,1.58);
    float w=sn(.0,.11,min(min(uv.x,1.-uv.x),min(uv.y,1.-uv.y)));
    return mix(baseSky(d),textureLod(skytex,clamp(uv,.001,.999),lod).rgb,w);
}
