in vec2 uv;
uniform sampler2D scene;
uniform float seed;
out vec4 frag;
vec3 aces(vec3 x){
    return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.);
}
void main(){
    vec2 p=uv-.5;
    vec3 a=textureLod(scene,uv,0.).rgb;
    vec3 b=textureLod(scene,uv,3.).rgb;
    vec3 c=textureLod(scene,uv,5.).rgb;
    vec3 e=textureLod(scene,uv,7.).rgb;
    vec2 sunUV=.5+.5*project(cam+sun*100.).xy/project(cam+sun*100.).w;
    vec2 offset=(uv-sunUV)*vec2(aspect,1.);
    float flare=exp(-4.42*length(offset));
    vec3 rgb=a+.046*max(b-.54,0.)+.067*max(c-.62,0.)+.044*max(e-.48,0.);
    rgb+=vec3(.084,.045,.02)*flare+.062*gold*exp(-abs(offset.y)*57.-abs(offset.x)*6.);
    rgb*=vec3(1.036,1.002,.982)*.649*(1.-.731*dot(p,p));
    rgb=pow(aces(rgb),vec3(.45455));
    rgb=mix(vec3(dot(rgb,vec3(.25,.64,.11))),rgb,1.03);
    rgb+=vec3(.004,.009,.014);
    rgb+=.015*(n(gl_FragCoord.xy+floor(seed*vec2(291.,463.)))-.5);
    frag=vec4(rgb,1.);
}
