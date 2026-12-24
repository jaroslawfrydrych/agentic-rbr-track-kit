"""Vertical shake of an onboard video: the view through the windscreen compared with the dashboard, above about 2 Hz. Gives CANDIDATES for bumps.
Usage: rbr_shake.py VIDEO OUT.csv --view X0,Y0,X1,Y1 --cabin X0,Y0,X1,Y1 [--width 960]
Windows are in pixels of the original frame. --view: distant scenery with texture, no wipers, no bonnet. --cabin: a fixed part of the car with sharp
edges, no hands or steering wheel. Save a frame first and choose them there: ffmpeg -ss 60 -i VIDEO -frames:v 1 frame.png
Output for every frame: t_s,shake_px,match_view,match_cabin (px of the scaled frame). Low match (under about 0.3, eyeballed) = blur, ignore it.
Needs ffmpeg and ffprobe, and a camera fixed to the car. Blur, steering and braking shake too: confirm on another lap, LiDAR or photos."""
import argparse, json, shutil, subprocess, sys, numpy as np

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('video'); p.add_argument('out'); p.add_argument('--view', required=True); p.add_argument('--cabin', required=True); p.add_argument('--width', type=int, default=960)
    if len(sys.argv) < 2: sys.exit(__doc__)
    a = p.parse_args()
    for x in ('ffmpeg', 'ffprobe'):
        if not shutil.which(x): sys.exit(f'{x} not found: install ffmpeg')
    import cv2
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height,avg_frame_rate', '-of', 'json', a.video], capture_output=True, text=True)
    s = (json.loads(r.stdout or '{}').get('streams') or [None])[0]
    if r.returncode or not s: sys.exit(f'{a.video}: no video stream. {r.stderr.strip()}')
    rate = s['avg_frame_rate']; num, _, den = rate.partition('/'); fps = float(num)/float(den or 1) if float(den or 1) else 0; w0, h0 = s['width'], s['height']
    if fps < 10: sys.exit(f'{a.video}: frame rate {rate}, at least 10 fps needed')
    W = min(a.width, w0)//2*2; H = round(h0*W/w0/2)*2; k = W/w0
    def window(name, t):
        try: x0, y0, x1, y1 = (int(v) for v in t.split(','))
        except ValueError: sys.exit(f'--{name} must be X0,Y0,X1,Y1')
        if not (0 <= x0 < x1 <= w0 and 0 <= y0 < y1 <= h0): sys.exit(f'--{name} {t} does not fit into the {w0}x{h0} frame')
        q = slice(round(y0*k), round(y1*k)), slice(round(x0*k), round(x1*k)); n = q[0].stop-q[0].start, q[1].stop-q[1].start
        if min(n) < 16: sys.exit(f'--{name}: too small, at least 16 px a side after scaling')
        return q, cv2.createHanningWindow(n[::-1], cv2.CV_32F)
    (view, hv), (cabin, hc) = window('view', a.view), window('cabin', a.cabin)
    # fps filter: a constant rate, so that frame number / fps is the time also in phone video with a variable rate
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', a.video, '-map', '0:v:0', '-vf', f'fps={rate},scale={W}:{H},format=gray', '-f', 'rawvideo', '-'], stdout=subprocess.PIPE)
    last, R = None, []
    while len(b := p.stdout.read(W*H)) == W*H:
        f = np.frombuffer(b, np.uint8).reshape(H, W).astype(np.float32)
        if last is not None:
            (_, yv), mv = cv2.phaseCorrelate(last[view], f[view], hv); (_, yc), mc = cv2.phaseCorrelate(last[cabin], f[cabin], hc); R.append((yv-yc, mv, mc))
        last = f
    if p.wait(): sys.exit('ffmpeg stopped with an error')
    if len(R) < 2*fps: sys.exit(f'only {len(R)} frames read: the video is too short')
    R = np.array(R); odd = lambda sec: max(3, int(round(sec*fps))//2*2+1); n, m = odd(.5), odd(.3)     # 15 and 9 frames at 30 fps
    v = np.clip(R[:, 0], -20, 20); v = v-np.convolve(v, np.ones(n)/n, 'same'); e = np.sqrt(np.convolve(v**2, np.ones(m)/m, 'same')); t = (np.arange(len(e))+1)/fps
    np.savetxt(a.out, np.c_[t, e, R[:, 1:]], delimiter=',', fmt='%.3f', header='t_s,shake_px,match_view,match_cabin', comments='')
    print(f'{a.out}: {len(e)} frames at {fps:.2f} fps, shake median {np.median(e):.2f} px, P95 {np.percentile(e, 95):.2f} px, match of the view {np.median(R[:, 1]):.2f}, of the cabin {np.median(R[:, 2]):.2f}')
    top = []
    for i in np.argsort(-e):
        if len(top) < 20 and all(abs(t[i]-t[j]) > 1 for j in top): top.append(i)
    print('strongest moments:', ', '.join(f'{t[i]:.1f} s ({e[i]:.1f} px)' for i in sorted(top)))

if __name__ == '__main__': main()
