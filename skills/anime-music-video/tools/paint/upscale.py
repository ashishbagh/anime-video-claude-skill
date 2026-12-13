"""Real-ESRGAN anime upscalers (archs re-implemented; weights from the official GitHub releases).
usage: esr.py <model: v3|6b> <out_w> <out_h> <in.png> <out.png> [more in/out pairs...]"""
import sys, time, torch, torch.nn as nn, torch.nn.functional as F, numpy as np
from PIL import Image
torch.set_num_threads(4)
import os
W = os.environ.get("ESR_WEIGHTS", os.path.join(os.path.dirname(os.path.abspath(__file__)), "weights")) + "/"  # realesr-animevideov3.pth / RealESRGAN_x4plus_anime_6B.pth from the Real-ESRGAN GitHub releases
class SRVGG(nn.Module):
    def __init__(s, nf=64, nc=16, up=4):
        super().__init__(); s.up = up
        b = [nn.Conv2d(3, nf, 3, 1, 1), nn.PReLU(nf)]
        for _ in range(nc): b += [nn.Conv2d(nf, nf, 3, 1, 1), nn.PReLU(nf)]
        b += [nn.Conv2d(nf, 3 * up * up, 3, 1, 1)]
        s.body = nn.ModuleList(b); s.ps = nn.PixelShuffle(up)
    def forward(s, x):
        o = x
        for m in s.body: o = m(o)
        return s.ps(o) + F.interpolate(x, scale_factor=s.up, mode="nearest")
class RDB(nn.Module):
    def __init__(s, nf=64, gc=32):
        super().__init__()
        s.conv1 = nn.Conv2d(nf, gc, 3, 1, 1); s.conv2 = nn.Conv2d(nf + gc, gc, 3, 1, 1)
        s.conv3 = nn.Conv2d(nf + 2 * gc, gc, 3, 1, 1); s.conv4 = nn.Conv2d(nf + 3 * gc, gc, 3, 1, 1)
        s.conv5 = nn.Conv2d(nf + 4 * gc, nf, 3, 1, 1); s.l = nn.LeakyReLU(0.2, True)
    def forward(s, x):
        x1 = s.l(s.conv1(x)); x2 = s.l(s.conv2(torch.cat((x, x1), 1)))
        x3 = s.l(s.conv3(torch.cat((x, x1, x2), 1))); x4 = s.l(s.conv4(torch.cat((x, x1, x2, x3), 1)))
        return s.conv5(torch.cat((x, x1, x2, x3, x4), 1)) * 0.2 + x
class RRDB(nn.Module):
    def __init__(s, nf=64, gc=32):
        super().__init__(); s.rdb1 = RDB(nf, gc); s.rdb2 = RDB(nf, gc); s.rdb3 = RDB(nf, gc)
    def forward(s, x): return s.rdb3(s.rdb2(s.rdb1(x))) * 0.2 + x
class RRDBNet(nn.Module):
    def __init__(s, nf=64, nb=6, gc=32):
        super().__init__()
        s.conv_first = nn.Conv2d(3, nf, 3, 1, 1); s.body = nn.Sequential(*[RRDB(nf, gc) for _ in range(nb)])
        s.conv_body = nn.Conv2d(nf, nf, 3, 1, 1); s.conv_up1 = nn.Conv2d(nf, nf, 3, 1, 1); s.conv_up2 = nn.Conv2d(nf, nf, 3, 1, 1)
        s.conv_hr = nn.Conv2d(nf, nf, 3, 1, 1); s.conv_last = nn.Conv2d(nf, 3, 3, 1, 1); s.l = nn.LeakyReLU(0.2, True)
    def forward(s, x):
        f = s.conv_first(x); f = f + s.conv_body(s.body(f))
        f = s.l(s.conv_up1(F.interpolate(f, scale_factor=2, mode="nearest")))
        f = s.l(s.conv_up2(F.interpolate(f, scale_factor=2, mode="nearest")))
        return s.conv_last(s.l(s.conv_hr(f)))
def load(kind):
    net, f = (SRVGG(), "animev3.pth") if kind == "v3" else (RRDBNet(), "x4anime.pth")
    sd = torch.load(W + f, map_location="cpu", weights_only=True)
    sd = sd.get("params_ema", sd.get("params", sd)); net.load_state_dict(sd); return net.eval()
if __name__ == "__main__":
    kind, ow, oh = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]); net = load(kind)
    a = sys.argv[4:]
    for i in range(0, len(a), 2):
        t = time.time()
        x = torch.from_numpy(np.asarray(Image.open(a[i]).convert("RGB"), np.float32) / 255).permute(2, 0, 1)[None]
        with torch.inference_mode(): y = net(x).clamp(0, 1)
        im = Image.fromarray((y[0].permute(1, 2, 0).numpy() * 255 + 0.5).astype(np.uint8))
        if (ow, oh) != im.size: im = im.resize((ow, oh), Image.LANCZOS)
        im.save(a[i + 1], quality=95); print(a[i + 1], round(time.time() - t, 1), "s", flush=True)
