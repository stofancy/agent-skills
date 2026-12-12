in vec3 start,vel;
in vec4 props;
in float life;
out vec4 details;
out vec4 stretch;
out vec3 color;
uniform float screenH;
void main(){
    gl_Position=vec4(2.,2.,2.,1.);gl_PointSize=1.;
    float t=q-props.x;
    float type=props.z,r=props.w;
    if(t<0.||t>life)return;
    bool mist=type>1.5&&type<2.5;
    float drag=mist?1.77:(type<.5?.55:.368);
    float dt=(1.-exp(-t*drag))/drag;
    float gravity=mist?1.3:9.81;
    vec3 w=start+vel*dt;
    w.y-=gravity*(t-dt)/drag;
    w.x+=mist?.81*t*t/(1.+t):.23*t*t;
    if(w.y<-.55||cam.z-w.z<.72)return;
    vec4 p=project(w);
    float px=.5*screenH/(fovy*p.w);
    float size=props.y*px;
    float opacity=sn(0.,.029,t)*sn(life,life*(mist?.33:.78),t)*sn(-.48,.038,w.y);
    float cs=max(0.,dot(normalize(w-cam),sun));
    float glow=pow(cs,10.);
    float speck=pow(.5+.5*sin(867.2*r+8.4*q),8.);
    float depth=sat((w.z+2.)/6.);
    vec2 streak=vec2(0.);
    vec3 bright=vec3(.93,1.12,1.27)+gold*(glow*1.02+.28);
    if(type>2.5){
        size*=1.07-.29*sn(.22,3.77,w.y);
        opacity*=.42*sn(life,life*.11,t);
        float white=sn(-.14,4.8,w.y)+.16*r;
        color=mix(vec3(.099,.222,.293),vec3(1.40,1.56,1.66),.04+.74*white)+gold*(.084+.53*white)*glow;
    }else if(mist){
        size*=.74+.86*t;
        opacity*=.016*sn(.0,.38,t);
        color=bright*.85;
    }else if(type>.5){
        size*=.71+.26*sn(0.,.64,t);
        opacity*=.27*sn(life,life*.046,t);
        color=mix(vec3(.167,.338,.40),bright,.09+.30*sn(.18,3.1,w.y)+.265*r);
    }else{
        float shutter=.002+.003*sn(.51,1.02,abs(q));
        vec2 dv=(vel.xy*exp(-drag*t)-vec2(5.4*sn(1.59,.59,q),gravity*dt));
        streak=dv*px*shutter;
        opacity*=.67*min(1.,size*size*.62)*min(1.,2.6*size/(length(streak)+.001));
        color=mix(vec3(.09,.22,.252),bright,.19+.74*r);
        color+=gold*speck*(.94+5.01*glow);
    }
    float lengthS=length(streak);
    float diam=max(1.48,size)+lengthS;
    if(opacity<.001)return;
    gl_PointSize=diam;
    gl_Position=p;
    details=vec4(type,r,t,opacity);
    stretch=vec4(streak/(lengthS+.00001),lengthS/diam,diam);
}
