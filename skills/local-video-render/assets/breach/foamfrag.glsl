in vec4 details;
in vec3 color;
in vec4 stretch;
out vec4 frag;
void main(){
    vec2 uv=(gl_PointCoord*2.-1.)*vec2(1.,-1.);
    float t=details.z,r=details.y;
    float a=details.w;
    vec3 c=color;
    if(details.x>2.5){
        float d=dot(uv,uv);
        if(d>1.)discard;
        float k=n(uv*2.84+vec2(r*678.,r*512.+t*.52));
        a*=sn(1.,.07,d+.89*(k-.5))*(.35+.93*n(uv*5.32+r*216.));
        c*=.64+.52*k;
    }else if(details.x>1.5){
        float d=dot(uv,uv);
        if(d>1.)discard;
        float v=fbm(uv*1.96+vec2(r*467.-t*.24,133.*r+.46*t));
        a*=sn(1.,.0,d)*sn(.18,.77,v);
    }else if(details.x>.5){
        float d=dot(uv,uv);
        if(d>1.)discard;
        float k=n(uv*2.32+r*696.);
        a*=sn(1.,.14,d+.56*(k-.5));
        c*=.73+.48*k;
    }else{
        vec2 dir=stretch.xy;
        vec2 dd=uv-dir*clamp(dot(uv,dir),-stretch.z,stretch.z);
        vec2 x=dd/max(.03,1.-stretch.z);
        float rr=length(x);
        if(rr>1.)discard;
        a*=sn(1.,.48,rr);
        c*=.35+.7*rr+2.25*sn(.48,.04,length(x-vec2(.21,.34)));
    }
    frag=vec4(c,a);
}
