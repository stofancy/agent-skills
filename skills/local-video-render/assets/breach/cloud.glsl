in vec2 uv;
out vec4 frag;
float field(vec3 p,int oct){
    vec3 x=p*vec3(1.41,1.03,1.69)+vec3(18.3,.87,66.3);
    float a=.535*n3(x)+.265*n3(x*2.13);
    if(oct>=3)a+=.12*n3(x*4.73)+.054*n3(x*10.91)+.026*n3(x*24.33);
    else a+=.098;
    return 3.3*max(0.,a-.486-.089*sq((p.y-1.39)*2.24));
}
void main(){
    vec3 d=normalize(vec3(uv*vec2(3.4,1.58)-vec2(1.7,.17),-1.));
    float h=d.y;
    float c=max(0.,dot(d,sun));
    vec3 col=baseSky(d);
    vec2 p=d.xz/(max(.0,h)+.082);
    float cirrus=fbm(p*vec2(1.53,4.27)+fbm(p*2.3)*1.76);
    col=mix(col,vec3(1.05,1.08,1.08)+gold*pow(c,12.)*1.42,sn(.47,.83,cirrus)*.42);
    float tr=1.;
    vec3 clouds=vec3(0.);
    float delta=1.19/(47.*max(h,.047));
    float z=.84/max(h,.047)+n(gl_FragCoord.xy)*delta;
    if(h>.009){
        for(int i=0;i<47;i++){
            vec3 x=z*d;
            float f=field(x,5);
            if(f>.001){
                float den=field(x+sun*.13,2)*.26+field(x+sun*.45,2)*.41+field(x+sun*.95,2)*.5+field(x+sun*1.6,2)*.59;
                vec3 warm=vec3(1.,.769,.55)*exp(-den*4.1)*(.48+1.38*pow(c,6.)+4.0*pow(c,80.));
                vec3 light=mix(vec3(.092,.139,.212),vec3(.555,.707,.87),sn(.74,2.13,x.y))+.18*pow(c,7.);
                float a=1.-exp(-delta*6.7*f);
                clouds+=(warm+light)*a*tr;
                tr*=1.-a;
                if(tr<.007)break;
            }
            z+=delta;
        }
    }
    col=mix(col,col*tr+clouds,sn(.012,.19,h)*.91);
    float r=length(sun-d);
    col+=gold*(.027/(.0029+r*r)+sn(.016,.008,r)*36.)*(.54+.46*tr);
    col*=.789+.214*sn(.71,1.,c)+.157*(cirrus-.5);
    col=mix(col,vec3(.77,.872,.87)+gold*(.28+1.01*pow(c,9.)),.56*exp(-abs(h)*15.));
    frag=vec4(col,1.);
}
