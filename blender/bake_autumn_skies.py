"""Prepare seamless latitude/longitude skies from the full Poly Haven JPGs in README."""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(__file__).resolve().parents[1] / "public" / "textures"
SKIES = {
    # Source U and elevation are measured from the sun in the matching Radiance HDR.
    # Target azimuth is in Three.js world coordinates, measured from -Z toward +X.
    "dusk": ("kloppenheim_06_puresky", .60986, 6.33, -.46488, 2.20),
    "dawn": ("belfast_sunset_puresky", .60962, 1.875, 1.44, 1.875),
    "morning": ("kloppenheim_05_puresky", .59985, 74.53, 1.92, 74.53),
    "afternoon": ("kloofendal_48d_partly_cloudy_puresky", .59521, 47.90, -1.94, 47.90),
}


def smooth(low, high, value):
    t = np.clip((value-low)/(high-low), 0, 1)
    return t*t*(3-2*t)


def grade(rows, bearing, elevation, period):
    if period not in ("dusk", "dawn"):
        return rows
    lum = rows @ np.array((.23, .67, .10), dtype=np.float32)
    sunward = .5+.5*np.cos(bearing)
    altitude = np.maximum(elevation, 0)
    warmth = (.18+.82*sunward**1.8)*np.exp(-2.7*altitude)
    neutral = 1-smooth(.015,.27,rows[...,2]-rows[...,0])
    light = smooth(.2,.88,lum)
    if period == "dusk":
        sunset = warmth*(.39+.41*light+.20*neutral)
        rows[...,0] += (1-rows[...,0])*.36*sunset
        rows[...,1] *= 1-.055*sunset
        rows[...,2] *= 1-.36*sunset
        rows += ((lum-.45)*.13*neutral)[...,None]
    else:
        rose = warmth*(.41+.59*neutral)
        rows[...,0] += (1-rows[...,0])*.20*rose
        rows[...,1] *= 1-.055*rose
        rows[...,2] *= 1-.065*rose
    return rows


def build(folder):
    for period, (name, source_u, source_alt, sun_azimuth, target_alt) in SKIES.items():
        source = Image.open(folder / (name+".jpg")).convert("RGB")
        width = 8192 if period == "dusk" else 4096
        height = width//2
        if source.width < width or source.height < height or source.width != 2*source.height:
            raise ValueError(f"{name} needs a full-resolution 2:1 panorama")
        source = np.asarray(source.resize((width,height),Image.Resampling.LANCZOS))
        target_u = .25+sun_azimuth/math.tau
        source = np.roll(source,round((target_u-source_u)*width),axis=1)
        bearing = ((np.arange(width,dtype=np.float32)+.5)/width-target_u)*math.tau
        elevation = (.5-(np.arange(height,dtype=np.float32)+.5)/height)*math.pi
        tilt = math.radians(source_alt-target_alt)
        # Centre the sun while fixing the poles. The remap spans the entire sphere.
        warped = elevation+tilt*np.cos(elevation)**2/math.cos(math.radians(target_alt))**2
        ys = np.clip((.5-warped/math.pi)*height-.5,0,height-1)
        first = np.floor(ys).astype(int)
        next_row = np.minimum(first+1,height-1)
        fraction = (ys-first).astype(np.float32)[:,None,None]
        result = np.empty_like(source)
        for begin in range(0,height,64):
            window = slice(begin,begin+64)
            a = source[first[window]].astype(np.float32)/255
            b = source[next_row[window]].astype(np.float32)/255
            color = a+(b-a)*fraction[window]
            color = grade(color,bearing,elevation[window,None],period)
            result[window] = np.uint8(np.clip(color,0,1)*255+.5)
        image = Image.fromarray(result)
        if period == "dusk":
            image.save(OUT / "autumn-sky-dusk-8k.jpg",quality=90,subsampling=0,optimize=True)
            image = image.resize((4096,2048),Image.Resampling.LANCZOS)
        image.save(OUT / f"autumn-sky-{period}.jpg",quality=92,subsampling=0,optimize=True)


if __name__ == "__main__":
    build(Path(sys.argv[1]))
