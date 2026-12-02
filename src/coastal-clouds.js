import * as THREE from 'three'

// Bake the hemisphere once. Each bank is a cluster of overlapping domes with
// an uneven, flatter base. Both sky and water read the same optical depth and
// normal, so reevaluating reception from the current sun costs one texture tap.
export function makeCloudMap() {
  const w=2048, h=384, top=.78, tau=Math.PI*2
  const relief=new Float32Array(w*h)
  const pixels=new Uint8Array(w*h*4)
  let seed=275811
  function random() {
    seed=(Math.imul(seed,1664525)+1013904223)>>>0
    return seed/4294967296
  }
  const noise=new Float32Array(256*64)
  for (let i=0;i<noise.length;i++) noise[i]=random()
  function sample(x,y) {
    const a=Math.floor(x), b=Math.floor(y)
    const fx=x-a, fy=y-b, u=fx*fx*(3-2*fx),v=fy*fy*(3-2*fy)
    const row=(b&63)*256, next=((b+1)&63)*256
    const i=a&255,j=(a+1)&255
    return (noise[row+i]*(1-u)+noise[row+j]*u)*(1-v)+(noise[next+i]*(1-u)+noise[next+j]*u)*v
  }
  const banks=[[-3.00,.045,.29,.093],[-2.46,.18,.27,.128],[-2.03,.033,.21,.07],
    [-1.65,.065,.31,.115],[-1.13,.23,.27,.118],[-.70,.030,.20,.072],
    [-.30,.112,.22,.107],[.11,.034,.13,.055],[.36,.19,.25,.125],
    [.83,.057,.36,.103],[1.40,.29,.23,.16],[1.86,.042,.35,.106],
    [2.48,.148,.33,.139],[2.83,.033,.12,.05]]
  for (const [bearing,base,span,rise] of banks) {
    const count=6+Math.floor(random()*3)
    for (let j=0;j<count;j++) {
      const u=j/(count-1)*2-1
      const radiusX=span*(.21+.20*random())
      const radiusY=rise*(.31+.34*(1-u*u)+.28*random())
      const rx=radiusX*w/tau, ry=radiusY*h/top
      const cx=(.5+(bearing+u*span*.85+(random()-.5)*span*.14)/tau)*w
      const bottomJitter=(random()-.5)*rise*.16
      const cy=(base+radiusY*(.40+.20*random())+bottomJitter)/top*h
      const low=Math.max(0,Math.floor(cy-1.13*ry)), high=Math.min(h-1,Math.ceil(cy+1.13*ry))
      for(let y=low;y<=high;y++) {
        const dy=(y+.5-cy)/ry
        for(let x=Math.floor(cx-1.13*rx);x<=Math.ceil(cx+1.13*rx);x++) {
          const sx=x&(w-1), idx=y*w+sx
          const dx=(x+.5-cx)/rx
          const scallop=(sample(sx/15,y/10)-.5)*.60+(sample(sx/6,y/4)-.5)*.32+(sample(sx/3,y/2)-.5)*.13
          const cap=1-dx*dx-dy*dy+scallop
          const underside=((y+.5)*top/h-base-bottomJitter)*h/top*.065
             +(sample(sx/32,base*235)-.5)*.74+(sample(sx/12,y/6)-.5)*.36
          const mound=Math.min(cap,Math.max(0,underside*.80+.10*cap))
          if(mound>relief[idx]) relief[idx]=mound
        }
      }
    }
  }
  // Use broader density gradients for light than for the silhouette. Sunlight
  // scatters across several neighbouring lobes instead of outlining each wisp.
  const diffuse=new Float32Array(relief.length)
  for(let y=0;y<h;y++) {
    const north=Math.min(h-1,y+3)*w, south=Math.max(0,y-3)*w
    for(let x=0;x<w;x++) {
      const i=y*w+x
      diffuse[i]=relief[i]*.32+(relief[north+x]+relief[south+x])* .14
        +(relief[y*w+((x+5)&(w-1))]+relief[y*w+((x-5)&(w-1))])*.20
    }
  }
  for(let y=0;y<h;y++) {
    for(let x=0;x<w;x++) {
      const i=y*w+x,value=relief[i]
      const dx=(diffuse[y*w+((x+3)&(w-1))]-diffuse[y*w+((x-3)&(w-1))])/6
      const dy=(diffuse[Math.min(h-1,y+2)*w+x]-diffuse[Math.max(0,y-2)*w+x])*.25
      const nx=-dx*15, ny=-dy*19, length=Math.hypot(nx,ny,1)
      const g=Math.max(0,Math.min(1,value*2.6))
      const px=i*4
      pixels[px]=Math.round(255*g*g*(3-2*g))
      pixels[px+1]=Math.round(127.5*(1+nx/length))
      pixels[px+2]=Math.round(127.5*(1+ny/length))
      // A distinct, higher layer of thin wind-stretched fibres.
      const warp=sample(x/38,y/33)*2.2+.7*Math.sin(x/w*tau*5+.2)
      const cirrus=sample(x/74,y/8+warp)*.64+sample(x/27,y/4+warp*1.8)*.23+sample(x/12,y/2+warp*3.2)*.13
      pixels[px+3]=Math.round(255*Math.max(0,Math.min(1,(cirrus-.69)*5.5))*Math.min(1,Math.max(0,(y/h-.26)*4)))
    }
  }
  const texture=new THREE.DataTexture(pixels,w,h,THREE.RGBAFormat)
  texture.wrapS=THREE.RepeatWrapping
  texture.minFilter=THREE.LinearMipmapLinearFilter
  texture.magFilter=THREE.LinearFilter
  texture.generateMipmaps=true
  texture.needsUpdate=true
  return texture
}
