in vec2 grid;
out vec3 W;
out vec4 param;
out vec2 radial;
out float dt;
void main(){
    float a=grid.x*2.*pi;
    float v=grid.y;
    vec2 dir=vec2(cos(a),sin(a));
    vec2 id=dir*vec2(13.,6.)+float(mode)*64.;
    float broad=fbm(id*.25);
    float cut=fbm(id*1.28);
    float spray=fbm(id*3.42+v*1.93);
    float strength=.12+.76*broad+.92*(cut-.34)+.57*(spray-.43);
    float t=q;
    vec2 base,side;
    float impulse;
    if(mode==0){
        dt=t+1.485-.15*(1.-broad)-.081*cut;
        base=vec2(-5.51,0.)+dir*vec2(1.37,1.02);
        side=vec2(2.63,.0)+dir*vec2(2.78,2.69);
        impulse=6.63;
    }else if(mode==1){
        dt=t-.80-.105*pow(abs(dir.x),4.)-.22*cut;
        base=vec2(5.52,.21)+dir*vec2(5.94,1.19);
        side=vec2(1.25,0.)+dir*vec2(3.48,4.44);
        impulse=10.02;
    }else if(mode==2){
        dt=t-1.075-.217*broad;
        base=vec2(6.35,.0)+dir*vec2(4.54,1.52);
        side=dir*vec2(2.46,2.81);
        impulse=7.94;
    }else{
        dt=t+.88-.12*broad;
        base=vec2(-5.69,0.)+dir*vec2(1.7,1.28);
        side=dir*vec2(1.74,1.59);
        impulse=5.27;
    }
    t=max(0.,dt);
    float f=(1.-exp(-t*.71))/.71;
    float decay=9.81*(t-f)/.71;
    float top=max(.0,impulse*strength*f-decay);
    float h=(top+.47)*v-.47;
    vec2 uv=vec2(a*3.,v*1.31);
    float rough=fbm(id*.82+vec2(v*3.,v*3.+.165*t));
    vec2 shift=side*f*(.42+.66*v);
    vec2 p=base+shift+dir*((1.93*rough-.97)+.45*(spray-.5))*(.36+v);
    W=vec3(p.x,h,p.y);
    param=vec4(uv,top,v);
    radial=dir;
    gl_Position=project(W);
}
