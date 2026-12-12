vec2 wake(vec2 p,float dt,float span){
    if(dt<-.3)return vec2(0.);
    float t=max(0.,dt);
    float l=length(vec2(p.x*.72,p.y));
    float amp=sn(-.22,.12,dt)*exp(-t*.61);
    float f=l-2.55*t;
    float ring=exp(-sq((f-2.4)*.46));
    float chop=n(p*.73+vec2(5.,7.));
    float h=amp*(.36*cos((f-2.)*2.31+chop)*ring+.22*cos((f-2.2)*1.43)*exp(-sq((f-1.6)*.24)));
    float sheet=sn(span+.94,span*.47,abs(p.x));
    h+=span*.086*sn(-.22,.15,dt)*exp(-sq((t-.21)*2.01))*sheet*exp(-sq((abs(p.y)-1.36-2.49*t)*1.17))*(.32+chop);
    float foam=sn(-.19,.12,dt)*(exp(-t*.212)*sn(1.23,.48,l/(span*.60+2.42*t))+.81*amp*ring);
    return vec2(h,foam);
}
vec2 totalWake(vec2 p){
    return wake(p-vec2(-5.2,0.),q+1.26,3.85)*vec2(.75,.88)+wake(p-vec2(5.88,0.),q-1.02,7.4);
}
