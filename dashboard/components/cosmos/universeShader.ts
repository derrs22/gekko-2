/** Continuous sky, gravitational lens and an inclined, turbulent accretion sheet. */
export const universeFragment = /* glsl */ `
precision highp float;
uniform float time;
uniform vec2 resolution;
uniform vec2 center;
uniform float radius;
uniform float presence;
uniform float attention;
uniform vec2 pointer;
uniform sampler2D skyMap;
uniform float skyReady;
uniform float skyAspect;
uniform float lightTheme;
varying vec2 vUv;

float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
float noise(vec2 p){
  vec2 i=floor(p),f=fract(p); f=f*f*(3.-2.*f);
  return mix(mix(hash(i),hash(i+vec2(1.,0.)),f.x),mix(hash(i+vec2(0.,1.)),hash(i+1.),f.x),f.y);
}
float turbulence(vec2 p){
  float n=0.,a=.56;
  for(int i=0;i<3;i++){n+=a*noise(p);p=mat2(.8,-.6,.6,.8)*p*2.06+9.7;a*=.48;}
  return n;
}
vec3 sky(vec2 uv){
  vec2 mapped=uv-.5;
  float aspect=resolution.x/resolution.y;
  if(aspect>skyAspect)mapped.y*=skyAspect/aspect;
  else mapped.x*=aspect/skyAspect;
  mapped+=.5+pointer*.009+vec2(sin(time*.016),cos(time*.013))*.0014;
  vec3 color=mix(vec3(.006,.012,.027),vec3(.98,.97,.99),lightTheme);
  if(skyReady>.5){
    vec3 photograph=texture2D(skyMap,clamp(mapped,vec2(.002),vec2(.998))).rgb;
    color=mix(photograph*.77,mix(photograph,vec3(.986,.98,1.),.16),lightTheme);
  }else{
    float cloud=turbulence(mapped*4.);
    color+=mix(vec3(.036,.027,.095)*cloud*cloud,-vec3(.085,.10,.023)*cloud,lightTheme);
  }
  return color;
}
void main(){
  vec2 screen=vUv*resolution;
  vec2 local=(screen-center)/max(radius,1.);
  // A consistent inclination ties the far lensed arc to the near disk.
  vec2 q=mat2(.978,-.208,.208,.978)*local;
  float r=length(q),angle=atan(q.y,q.x);
  float influence=presence*exp(-max(0.,r-1.)*.9);
  vec2 deflection=local/max(dot(local,local),.8)*radius/resolution;
  vec3 color=sky(vUv+deflection*.22*influence);
  vec3 glow=vec3(0.);

  if(presence>.001&&r<3.3){
    float shadow=1.-smoothstep(.89,.935,r);
    float diskRadius=length(vec2(q.x,q.y*5.9));
    float diskAngle=atan(q.y*5.9,q.x);
    float flow=turbulence(vec2(diskRadius*17.,diskAngle*3.-time*.24));
    float strands=.38+.62*pow(.5+.5*sin(diskRadius*108.+flow*15.-time*.52),2.);
    float diskMask=smoothstep(.97,1.18,diskRadius)*(1.-smoothstep(2.35,3.0,diskRadius));
    float disk=exp(-pow(q.y*10.,2.))*diskMask*(.38+flow*.65)*strands;
    float nearSide=1.-smoothstep(-.025,.035,q.y);
    // Doppler asymmetry: one edge burns hotter, the opposite fades to ember.
    float doppler=.78+.7*(1.-smoothstep(-1.5,1.5,q.x));
    vec3 hot=mix(vec3(1.3,.37,.13),vec3(1.6,1.23,.77),clamp(flow+.12,0.,1.));
    glow+=hot*disk*doppler*mix(.65,1.7,nearSide)*(1.-shadow);

    // Light from behind wraps above and below the event horizon.
    float arcRadius=length(vec2(q.x,q.y*.89));
    float arcNoise=turbulence(vec2(angle*5.-time*.16,arcRadius*25.));
    float arcThreads=.48+.52*pow(.5+.5*sin(arcRadius*142.+arcNoise*17.-time*.42),2.);
    float upper=smoothstep(-.16,.55,q.y);
    float arc=exp(-pow((arcRadius-1.10)*12.,2.))*arcThreads*(.28+upper*1.65);
    float photon=exp(-abs(r-.953)*102.)*(.7+.3*sin(angle+1.4));
    float bloom=exp(-pow((r-1.07)*3.7,2.))*(.12+upper*.13);
    glow+=mix(vec3(1.25,.49,.19),vec3(1.5,1.23,.83),arcNoise)*(arc*.72+photon*.95+bloom);
    glow*=1.-shadow;
    color=mix(color,vec3(.0003,.0005,.0012),shadow*presence);

    // The near sheet crosses the shadow, rather than drawing a planetary ring.
    float frontY=q.y+.105+sin(q.x*1.55)*.009;
    float frontSpan=1.-smoothstep(2.05,2.96,abs(q.x));
    float front=exp(-pow(frontY*24.,2.))*frontSpan;
    float frontEnvelope=exp(-pow(frontY*8.,2.))*frontSpan;
    float frontNoise=turbulence(vec2(q.x*25.-time*.46,frontY*170.));
    float veins=.43+.57*pow(.5+.5*sin(frontY*760.+frontNoise*8.),2.);
    glow+=vec3(1.1,.60,.30)*frontEnvelope*(.23+frontNoise*.16)*doppler;
    glow+=mix(vec3(1.4,.63,.28),vec3(1.8,1.43,.97),frontNoise)*front*veins*doppler;
    glow+=vec3(.20,.17,.52)*exp(-pow((r-1.8)*1.55,2.))*.15;
    glow*=presence*(1.+attention*.14);

    if(lightTheme>.5){
      vec3 emission=1.-exp(-glow*1.05);
      float coverage=clamp(max(emission.r,max(emission.g,emission.b)),0.,.96);
      color=mix(color,mix(vec3(.76,.60,.47),emission,coverage),coverage);
    }else color+=glow;
  }
  if(lightTheme<.5){
    float vignette=1.-smoothstep(.25,.85,length((vUv-.5)*vec2(.8,1.)));
    color*=.78+.22*vignette;
    color=1.-exp(-color*1.15);
  }
  gl_FragColor=vec4(color,1.);
}
`;
