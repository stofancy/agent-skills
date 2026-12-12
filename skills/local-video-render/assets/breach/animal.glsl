in vec3 pos,normal;
in vec4 attrs;
in float bumps;
out vec3 W,N;
out vec4 A;
out float bump;
void main(){
    W=pos;N=normal;A=attrs;bump=bumps;
    if(mode==1){
        vec2 p=vec2((pos.x-core.x)*(1.+.041*min(pos.y,0.)),pos.z-.55*pos.y);
        gl_Position=vec4(p/vec2(12.,10.),-pos.y/22.,1.);
    }else if(mode==2)gl_Position=vec4((pos.x-core.x)/12.,pos.y/7.-1.,-pos.z/20.,1.);
    else gl_Position=project(pos);
}
