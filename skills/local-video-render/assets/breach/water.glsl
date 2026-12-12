in vec3 W;
in vec2 P,impact;
in float lod;
out vec4 frag;
void main(){
    vec3 V=normalize(cam-W);
    float d=distance(cam,W);
    vec2 a=P/148.,b=P/26.,c=P/4.5,e=P/.76;
    vec4 slope=texture(slope0,a)+texture(slope1,b)+texture(slope2,c)+texture(slope3,e);
    float steep=texture(sea0,a).a+texture(sea1,b).a+texture(sea2,c).a+.7*texture(sea3,e).a;
    vec2 slopeW=vec2(totalWake(P+vec2(.068,0.)).x-impact.x,totalWake(P+vec2(0.,.068)).x-impact.x)/.068;
    vec2 sl=slope.xy+slopeW;
    float det=(1.+slope.w)*(1.-steep-slope.w)-slope.z*slope.z;
    vec3 N=normalize(vec3(-(1.-steep-slope.w)*sl.x+slope.z*sl.y,max(.12,det),-(1.+slope.w)*sl.y+slope.z*sl.x));
    float nv=max(.02,dot(N,V));
    vec3 R=reflect(-V,N);
    R.y=abs(R.y);
    float fr=.023+.923*pow(1.-nv,4.61);
    float sd=max(dot(R,sun),.0);
    vec3 light=sky(R,4.25);
    if(W.z>0.&&R.z<-.01&&abs(q)<1.68){
        vec3 pos=W-R*W.z/R.z;
        vec2 uv=vec2((pos.x-core.x)/24.+.5,pos.y/14.);
        if(all(lessThan(abs(uv-.5),vec2(.5)))){
            vec4 sampleR=textureLod(refl,uv,1.8);
            light=mix(light,sampleR.rgb,sampleR.a);
        }
    }
    float tail=sn(.9,.0,abs(P.x-core.x)/8.);
    vec2 k=P-vec2(core.x,0.);
    float subs=sn(1.33,.14,length(k*vec2(.13,.24)))*sn(-2.3,1.7,core.y)*(1.-sn(1.09,1.68,q));
    vec3 deep=vec3(.0065,.066,.097)*(1.-.78*subs);
    float back=pow(max(.0,dot(V,-sun)),3.);
    vec3 scatter=vec3(.018,.172,.181)*sn(-.28,.71,W.y+.38*steep)*(.42+back)*(1.-.75*subs);
    vec3 water=deep+scatter;
    if(q<1.86&&W.z> -5.4){
        vec2 uv=vec2(k.x/24.,k.y/20.)+.5+clamp(sl,vec2(-.53),vec2(.53))*(.025+.02*sn(-1.4,-4.,core.y));
        if(all(lessThan(abs(uv-.5),vec2(.5)))){
            vec4 wh=textureLod(under,uv,1.);
            float trans=sn(.27,.814,wh.a);
            water=mix(water,vec3(.001,.017,.029)+wh.rgb*vec3(.11,.377,.462),trans*.96);
            fr*=1.-.892*trans*sn(1.,.36,q);
        }
    }
    float spec=32.*pow(sd,195.)+254.*pow(sd,1630.);
    vec3 col=mix(water,light,fr)+fr*gold*spec;
    float chop=sn(.58,.96,steep)*sn(.07,.39,W.y)*.79;
    vec2 r=P-vec2(q*.39,q*.22);
    float noise1=fbm(2.05*r+n(.53*r+q*.28)*1.49);
    float noise2=fbm(14.*r+vec2(n(P*4.7),n(P*3.3))*3.2);
    float spray=impact.y*(1.01+.55*steep)+chop;
    float froth=sn(.51,.92,spray+(noise1-.5)*1.63+(noise2-.5)*1.25);
    froth+=.27*sn(.17,.92,spray)*(1.-froth);
    vec3 ivory=vec3(.74,.868,.91)*(.32+.63*noise2+.44*max(.0,dot(N,sun)))*(1.-.33*subs);
    col=mix(col,ivory,froth);
    col=mix(col,fog+gold*pow(max(.0,dot(-V,sun)),10.)*.41,1.-exp(-d*.00245));
    frag=vec4(col,1.);
}
