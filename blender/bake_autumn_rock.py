"""Bake matching albedo, surface relief and tidal masks for the limestone shader."""
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
TEXTURES = ROOT / "public" / "textures"
SIZE = 1024
METRES = 3.15


def lowpass(field, pixels):
    fy = np.fft.fftfreq(SIZE)[:, None]
    fx = np.fft.rfftfreq(SIZE)[None, :]
    kernel = np.exp(-2 * (np.pi * pixels)**2 * (fx*fx + fy*fy))
    return np.fft.irfft2(np.fft.rfft2(field) * kernel, s=field.shape, axes=(0, 1))


def normalize(field, lo, hi):
    a, b = np.percentile(field, (lo, hi))
    return np.clip((field-a)/(b-a), 0, 1)


def save_jpg(name, data):
    Image.fromarray(np.uint8(np.clip(data, 0, 1)*255+.5)).save(
        TEXTURES / ("autumn-limestone-"+name+".jpg"), quality=95, subsampling=0)


def build():
    source = ROOT / "blender" / "references" / "autumn-limestone-surface.png"
    tile = np.asarray(Image.open(source).convert("RGB").resize((SIZE, SIZE), Image.Resampling.LANCZOS),
                      dtype=np.float32)/255
    # Overlap 48 px at either end of each axis. The neighbouring tile then continues
    # the exact same mineral field across the boundary as well as through the mip levels.
    for axis in (0, 1):
        band = 48
        layer = np.moveaxis(tile, axis, 0)
        t = (np.arange(band, dtype=np.float32)+.5)/band
        t = (t*t*(3-2*t))[:, None, None]
        overlap = layer[-band:]*(1-t)+layer[:band]*t
        tile = np.moveaxis(np.concatenate((overlap, layer[band:-band]), axis=0), 0, axis)
    tile = np.asarray(Image.fromarray(np.uint8(tile*255+.5)).resize((SIZE, SIZE), Image.Resampling.LANCZOS))/255
    luminance = tile @ [.23, .60, .17]
    save_jpg("diff", tile)

    # Approximate shallow surface relief from pitting and fractured plates at different
    # spatial scales. The rosy mineral colour does not change the height of an entire slab.
    grit = luminance-lowpass(luminance, 1.6)
    chips = lowpass(luminance, 1.6)-lowpass(luminance, 9)
    beds = lowpass(luminance, 9)-lowpass(luminance, 37)
    height = grit*.009 + chips*.085 + beds*.18
    dx = (np.roll(height, -1, 1)-np.roll(height, 1, 1))*SIZE/(2*METRES)
    dy = (np.roll(height, -1, 0)-np.roll(height, 1, 0))*SIZE/(2*METRES)
    normal = np.stack((-dx, dy, np.ones_like(dx)), axis=-1)
    normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
    save_jpg("nor_gl", .5+.5*normal)
    encoded = np.uint16(np.clip(.5+height/.12, 0, 1)*65535+.5)
    Image.fromarray(encoded).save(TEXTURES / "autumn-limestone-height.png")

    # Salt precipitates on protruding grains. Moisture persists in pits and joints.
    salt = normalize(grit+.24*chips, 84, 99.5)
    pore = normalize(-chips-.42*grit, 13, 96)
    marbling = normalize(lowpass(luminance, 14), 4, 96)
    roughness = .61+.28*pore+.075*marbling
    retention = np.clip(.08+.54*(1-marbling)+.38*pore, 0, 1)
    save_jpg("shore", np.stack((salt, roughness, retention), axis=-1))


if __name__ == "__main__":
    build()
