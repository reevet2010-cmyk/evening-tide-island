// Signed shoreline distance is positive inland. Phase zero is the breaking crest.
// The land shader, water displacement and foam all use this five-second shore clock.
export const autumnSwash = /* glsl */ `
#ifndef AUTUMN_SWASH_DEFINED
#define AUTUMN_SWASH_DEFINED
const float surfTau=6.28318530718;
float surfPhase(vec2 p,float sec) {
  float turn=sec*surfTau/20.;
  return 4.*turn+dot(p,vec2(.124,.064))+.56*sin(dot(p,vec2(.17,-.14)))+
    .28*sin(dot(p,vec2(.043,.062))+turn);
}
float breakerPhase(vec2 p,float edge,float sandy,float sec) {
  return surfPhase(p,sec)-edge*mix(1.88,1.19,sandy);
}
float washReach(vec2 p,float sandy,float sec) {
  float pulse=.5+.5*sin(surfPhase(p,sec)-.09);
  return mix(-.53,-.74,sandy)+mix(.88,2.22,sandy)*pulse*pulse;
}
float breakerZone(float edge,float sandy) {
  return smoothstep(mix(-4.2,-8.5,sandy),mix(-2.,-4.4,sandy),edge)*
    (1.-smoothstep(.22,mix(.65,1.50,sandy),edge));
}
#endif
`

export const autumnSurf = /* glsl */ `
${autumnSwash}
float surfHash(vec2 cell) {
  vec3 h=fract(vec3(cell.xyx)*vec3(.1031,.0973,.1099));
  h+=dot(h,h.yzx+33.33);
  return fract((h.x+h.y)*h.z);
}
float surfNoise(vec2 p) {
  vec2 cell=floor(p),t=fract(p);
  t=t*t*(3.-2.*t);
  return mix(mix(surfHash(cell),surfHash(cell+vec2(1.,0.)),t.x),
    mix(surfHash(cell+vec2(0.,1.)),surfHash(cell+1.),t.x),t.y);
}

// Connected liquid films enclose clear cells. Stretch the cells alongshore and
// advect their junctions together so the foam unravels without a flickering mask.
float surfFilm(vec2 p,vec2 drift,float footprint) {
  if(footprint>=.33)return .19;
  vec2 q=mat2(2.6,-.85,.96,3.8)*p+drift;
  q+=vec2(surfNoise(q*.64+drift),surfNoise(q.yx*.81-drift))*.94
    +vec2(.57*sin(q.y*1.34+drift.y),.46*sin(q.x*1.29-drift.x));
  vec2 cell=floor(q),f=fract(q);
  float first=8.,next=8.;
  for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++){
    vec2 b=vec2(float(i),float(j)), id=cell+b;
    vec2 feature=.22+.56*vec2(surfHash(id),surfHash(id+17.51));
    vec2 delta=b+feature-f;
    float r=dot(delta,delta);
    next=min(next,max(first,r));first=min(first,r);
  }
  float gap=sqrt(next)-sqrt(first);
  float aa=clamp(footprint*2.1,.014,.22);
  float thread=1.-smoothstep(max(.0,.078-aa),.078+aa,gap);
  return mix(thread,.19,smoothstep(.10,.33,footprint));
}

// X is fractional whitewater coverage, Y is the bright, freshly overturned lip.
vec2 autumnFoam(vec2 p,float edge,float sandy,float spectralMemory,float sec,float footprint,
  vec2 vessel,vec2 forward) {
  vec2 trail=vessel-p;
  float stern=dot(trail,forward), abeam=dot(trail,vec2(-forward.y,forward.x));
  float wakeEnvelope=smoothstep(1.65,3.25,stern)*(1.-smoothstep(7.,23.,stern))
    *(1.-smoothstep(.70+.24*max(stern,0.),1.15+.24*max(stern,0.),abs(abeam)));
  float coastal=breakerZone(edge,sandy);
  float whitecaps=smoothstep(.31,.82,spectralMemory)*(1.-smoothstep(.42,1.65,footprint));
  if(coastal+whitecaps+wakeEnvelope<.001) return vec2(0.);

  float turn=sec*surfTau/20.;
  vec2 drift=vec2(.56*sin(turn)+.19*sin(3.*turn),.54*cos(turn)-.16*cos(2.*turn));
  vec2 manifold=vec2(surfNoise(p*.58+drift*.22),surfNoise(p.yx*.63-drift*.31+37.))-.5;
  vec2 bent=p+manifold*.84;
  float foamPatch=surfNoise(p*.27+manifold*.53);
  float curl=surfNoise(bent*1.44+drift*.82);
  float activity=smoothstep(.19,.70,foamPatch+.16*sin(turn*2.+dot(p,vec2(.18,.22))));
  float phase=breakerPhase(p,edge,sandy,sec)+(curl-.5)*.77;
  float age=fract(phase/surfTau+.5)-.5;
  float aa=clamp(footprint*.20,.006,.08);
  float lip=(1.-smoothstep(.009,.032+aa,abs(age)))*coastal*(.12+.81*activity);
  float wakeBehindLip=smoothstep(-.025,.075,age)*(1.-smoothstep(.095,.45,age));
  float roller=coastal*wakeBehindLip*(.19+.72*activity);
  // The lip surges on isolated tongues of sand. Water churns in the pockets between headlands.
  float reach=washReach(p,sandy,sec)+(curl-.5)*.43;
  float runup=(1.-smoothstep(.025,mix(.29,.15,sandy)+aa,abs(edge-reach)))*(.18+.82*activity);
  float rockChurn=(1.-sandy)*coastal*(1.-smoothstep(.05,1.7,abs(edge+.45)))*
    (.27+.54*smoothstep(.37,.78,curl+.21*cos(phase)));

  // Bubbles merge into stretched webs. Remove subpixel strands before they can shimmer.
  float lace=surfFilm(bent,drift*.91,footprint);
  float scud=smoothstep(.41,.69,curl);
  float meshFilm=.06+.70*lace*smoothstep(.19,.69,curl)+.29*scud;
  if(footprint<.13) {
    float pinholes=surfNoise(bent*8.2+drift);
    meshFilm*=mix(.66,1.16,smoothstep(.27,.66,pinholes));
  }
  float oldFoam=whitecaps*mix(.27,.73,scud)*meshFilm;
  float lipFoam=max(lip,runup*.91)*(.37+.45*curl+.35*lace);
  float shoreFoam=lipFoam+max(roller,rockChurn)*meshFilm*(.84+.24*activity);

  // Propeller turbulence spreads down the centre while two thinner divergent wakes peel away.
  float wakeWidth=.24+.053*max(stern,0.);
  float meander=(curl-.5)*(.18+.025*max(stern,0.));
  float churn=exp(-pow((abeam+meander)/wakeWidth,2.))*(1.-smoothstep(4.,18.,stern));
  float arm=abs(abs(abeam+meander)-(.48+.235*max(stern-2.,0.)));
  float feather=1.-smoothstep(.046,.21+.015*max(stern,0.),arm);
  float shipFoam=wakeEnvelope*(churn*(.48+.46*scud)+feather*(.18+.65*scud))*meshFilm;
  return vec2(clamp(max(oldFoam,shoreFoam)+shipFoam,0.,.96),max(lipFoam,shipFoam*.62));
}
`
