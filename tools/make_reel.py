#!/usr/bin/env python3
"""Sternstunde Reel-Generator (1080x1920, 30 fps, H.264 + AAC).

Aufruf:  python3 tools/make_reel.py <spec.json> <ausgabe.mp4>

Die Spec ist eine JSON-Liste von Szenen. Typen:
  hook      {"line1","highlight","emoji"?}             große Aufmacherzeile
  big       {"lines":[...], "highlight", "after"?}    Aussage mit markiertem Wort
  card      {"badge"?, "emoji"?, "title", "text"?, "question"?}  weiße Rätselkarte
  countdown {"from": 5, "label"?}                      je 1 s pro Zahl, mit Ticks
  answer    {"label"?, "answer", "explain"?}           Auflösung mit Chime
  bullets   {"title", "items":[...]}                   bunte Pills
  outro     {"tagline"?}                               Sternstunde-Abspann
Optional je Szene: "dur" (Sekunden), "bg" (orange, teal, blue, green, purple,
pink, sunset, navy). Benötigt: python playwright (Chromium), ffmpeg, Poppins.
"""
import base64, json, os, subprocess, sys, tempfile, html, random

W, H, FPS = 1080, 1920, 30
HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "fonts")

BG = {
    "orange": "linear-gradient(170deg,#ffc928 0%,#ff9a3c 55%,#ff7a45 100%)",
    "teal":   "linear-gradient(170deg,#2fd6a8 0%,#9ad86a 55%,#ffd23f 100%)",
    "blue":   "linear-gradient(170deg,#2fd6a8 0%,#53c3e0 50%,#5aa9ff 100%)",
    "green":  "linear-gradient(170deg,#21c97a 0%,#3fd9b0 100%)",
    "purple": "linear-gradient(170deg,#4a6cf7 0%,#8b7cf6 55%,#c08cf5 100%)",
    "pink":   "linear-gradient(170deg,#ff7aa8 0%,#ff5f6d 100%)",
    "sunset": "linear-gradient(170deg,#2fd6a8 0%,#b5dc55 50%,#ffd23f 100%)",
    "navy":   "linear-gradient(170deg,#1a237e 0%,#162060 50%,#2b3fbf 100%)",
}
DEFAULT_DUR = {"hook": 2.6, "big": 3.2, "card": 6.0, "answer": 5.0,
               "bullets": 4.5, "outro": 3.5}
STAR_COLORS = ["#ffd23f", "#8b7cf6", "#ff6b8b", "#2fd6a8", "#ffffff", "#ff9a3c"]

def _font(name):
    return base64.b64encode(open(os.path.join(FONTS, name), "rb").read()).decode()

CSS = f"""
@font-face{{font-family:P;src:url(data:font/ttf;base64,{_font('Poppins-Bold.ttf')});font-weight:800}}
@font-face{{font-family:P;src:url(data:font/ttf;base64,{_font('Poppins-Medium.ttf')});font-weight:500}}
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:{W}px;height:{H}px;overflow:hidden;font-family:P,'Noto Color Emoji',sans-serif;
 color:#16205c;display:flex;flex-direction:column;align-items:center;justify-content:center;
 text-align:center;padding:0 90px;position:relative}}
.grid{{position:absolute;inset:0;background-image:linear-gradient(rgba(255,255,255,.12) 2px,transparent 2px),
 linear-gradient(90deg,rgba(255,255,255,.12) 2px,transparent 2px);background-size:60px 60px}}
.star{{position:absolute;font-size:40px}}
.z{{position:relative;z-index:2;display:flex;flex-direction:column;align-items:center}}
.w{{color:#fff}} .n{{color:#16205c}}
.h1{{font-weight:800;font-size:120px;line-height:1.1}}
.h2{{font-weight:800;font-size:96px;line-height:1.15}}
.h3{{font-weight:800;font-size:68px;line-height:1.2}}
.mark{{display:inline-block;padding:6px 34px;border-radius:22px;transform:rotate(-3deg);margin:18px 0;
 box-shadow:8px 8px 0 rgba(22,32,92,.9)}}
.mred{{background:#ef3b5d;color:#fff}} .myel{{background:#ffd23f;color:#16205c}} .mnav{{background:#16205c;color:#fff}}
.mblu{{background:#2d5bf0;color:#fff}}
.emo{{font-size:170px;margin-top:30px}}
.card{{background:#fff;border-radius:44px;padding:70px 60px;width:900px;box-shadow:14px 14px 0 #16205c}}
.card .t{{font-weight:800;font-size:62px;line-height:1.25}}
.card .x{{font-weight:500;font-size:48px;line-height:1.35;margin-top:24px}}
.card .q{{font-weight:800;font-size:58px;line-height:1.25;margin-top:44px;color:#ef3b5d}}
.badge{{font-weight:800;font-size:70px;background:#ffd23f;padding:6px 36px;border-radius:20px;
 transform:rotate(-3deg);box-shadow:8px 8px 0 #16205c;margin-bottom:50px}}
.ring{{width:430px;height:430px;border-radius:50%;background:#fff;border:34px solid #ffd23f;
 display:flex;align-items:center;justify-content:center;font-weight:800;font-size:230px;margin:60px 0}}
.pill{{white-space:nowrap;font-weight:800;font-size:46px;padding:22px 44px;border-radius:60px;margin:16px 0;
 box-shadow:6px 6px 0 rgba(22,32,92,.85)}}
.url{{font-weight:800;font-size:66px;background:#ffd23f;color:#16205c;padding:16px 44px;border-radius:24px;margin-top:70px}}
.sub{{font-weight:500;font-size:52px;color:#fff;margin-top:40px}}
"""

def e(s):
    # Zeilenumbruch im Text mit "\n" erzwingen
    return html.escape(str(s or "")).replace("\n", "<br>")

def stars(seed, n=22):
    r = random.Random(seed)
    out = []
    for _ in range(n):
        out.append(f'<div class="star" style="left:{r.randint(20,1020)}px;top:{r.randint(20,1860)}px;'
                   f'color:{r.choice(STAR_COLORS)};font-size:{r.randint(26,60)}px;'
                   f'transform:rotate({r.randint(0,60)}deg);opacity:{r.uniform(.55,.95):.2f}">★</div>')
    return "".join(out)

def body(sc, extra=None):
    t = sc["type"]
    if t == "hook":
        return (f'<div class="h2 n">{e(sc["line1"])}</div><div class="h1 mark mred">{e(sc["highlight"])}</div>'
                + (f'<div class="emo">{e(sc["emoji"])}</div>' if sc.get("emoji") else ""))
    if t == "big":
        lines = "".join(f'<div class="h2 {"w" if i == 0 else "n"}">{e(l)}</div>' for i, l in enumerate(sc["lines"]))
        return (lines + f'<div class="h1 mark mnav">{e(sc["highlight"])}</div>'
                + (f'<div class="h3 n">{e(sc["after"])}</div>' if sc.get("after") else ""))
    if t == "card":
        return ((f'<div class="badge">{e(sc["badge"])}</div>' if sc.get("badge") else "")
                + '<div class="card">'
                + (f'<div class="emo" style="margin:0 0 20px;font-size:130px">{e(sc["emoji"])}</div>' if sc.get("emoji") else "")
                + f'<div class="t">{e(sc["title"])}</div>'
                + (f'<div class="x">{e(sc["text"])}</div>' if sc.get("text") else "")
                + (f'<div class="q">{e(sc["question"])}</div>' if sc.get("question") else "")
                + '</div>')
    if t == "countdown":
        return (f'<div class="h3 w">Denk nach … 🤔</div><div class="ring">{extra}</div>'
                f'<div class="sub" style="font-weight:800">{e(sc.get("label","Antwort kommt gleich!"))}</div>')
    if t == "answer":
        return (f'<div class="h3 w">{e(sc.get("label","Richtig ist:"))} ✅</div>'
                f'<div class="h1 mark myel">{e(sc["answer"])}</div>'
                + (f'<div class="card" style="margin-top:70px"><div class="x" style="margin:0">{e(sc["explain"])}</div></div>'
                   if sc.get("explain") else ""))
    if t == "bullets":
        cols = [("#ffd23f", "#16205c"), ("#2fd6a8", "#16205c"), ("#ffffff", "#16205c"), ("#ff8fb1", "#16205c"), ("#8be0ff", "#16205c")]
        pills = "".join(f'<div class="pill" style="background:{cols[i%5][0]};color:{cols[i%5][1]}">'
                        f'<span style="color:#ef3b5d">★</span> {e(it)}</div>' for i, it in enumerate(sc["items"]))
        return f'<div class="h3 w" style="margin-bottom:40px">{e(sc["title"])}</div>' + pills
    if t == "outro":
        return ('<div style="font-size:260px;color:#ffd23f;line-height:1">★</div>'
                '<div class="h1 w">Sternstunde</div>'
                '<div class="h3" style="color:#ffd23f;font-size:56px">Nachhilfe in Wien</div>'
                f'<div class="h3 w" style="margin-top:50px">{e(sc.get("tagline","Damit du wieder\nan dich glaubst."))}</div>'
                '<div class="url">stern-stunde.at</div>')
    raise ValueError(f"Unbekannter Szenentyp: {t}")

def page(sc, idx, extra=None):
    bg = BG[sc.get("bg") or {"hook": "orange", "card": "sunset", "countdown": "blue", "answer": "green",
                             "bullets": "purple", "big": "pink", "outro": "navy"}[sc["type"]]]
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head>'
            f'<body style="background:{bg}"><div class="grid"></div>{stars(idx)}<div class="z">{body(sc, extra)}</div></body></html>')

def main():
    spec_path, out = sys.argv[1], sys.argv[2]
    scenes = json.load(open(spec_path, encoding="utf-8"))
    from playwright.sync_api import sync_playwright
    tmp = tempfile.mkdtemp(prefix="reel_")
    shots = []  # (png, dur, kind)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": W, "height": H})
        for i, sc in enumerate(scenes):
            if sc["type"] == "countdown":
                for k in range(int(sc.get("from", 5)), 0, -1):
                    f = os.path.join(tmp, f"s{i:02d}_{k}.png")
                    pg.set_content(page(sc, i, k)); pg.evaluate('document.fonts.ready'); pg.wait_for_timeout(150); pg.screenshot(path=f)
                    shots.append((f, 1.0, "tick"))
            else:
                f = os.path.join(tmp, f"s{i:02d}.png")
                pg.set_content(page(sc, i)); pg.evaluate('document.fonts.ready'); pg.wait_for_timeout(150); pg.screenshot(path=f)
                shots.append((f, float(sc.get("dur", DEFAULT_DUR[sc["type"]])), "chime" if sc["type"] == "answer" else ""))
        b.close()
    # Clips: sanfter Zoom-in + Einblenden
    clips = []
    for j, (f, d, kind) in enumerate(shots):
        c = os.path.join(tmp, f"c{j:02d}.mp4")
        n = int(round(d * FPS))
        zoom = "" if kind == "tick" else f"zoompan=z='1+0.04*on/{n}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n}:s={W}x{H}:fps={FPS},"
        vf = f"scale={W}:{H},{zoom}fade=t=in:st=0:d=0.25,format=yuv420p"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-t", f"{d}", "-i", f, "-vf", vf,
                        "-r", str(FPS), "-frames:v", str(n), "-c:v", "libx264", "-preset", "medium", "-crf", "20", c], check=True)
        clips.append((c, d, kind))
    lst = os.path.join(tmp, "list.txt")
    open(lst, "w").write("".join(f"file '{c}'\n" for c, _, _ in clips))
    video = os.path.join(tmp, "v.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", video], check=True)
    total = sum(d for _, d, _ in clips)
    # Audio: leiser Klangteppich + Ticks im Countdown + Chime bei der Auflösung
    parts, t = [], 0.0
    for _, d, kind in clips:
        if kind == "tick":
            parts.append(f"sine=f=1400:d=0.06,volume=0.5,adelay={int(t*1000)}|{int(t*1000)}")
        if kind == "chime":
            for k, fr in enumerate((784, 988, 1319)):
                ms = int((t + k * 0.12) * 1000)
                parts.append(f"sine=f={fr}:d=0.35,afade=t=out:st=0.05:d=0.3,volume=0.35,adelay={ms}|{ms}")
        t += d
    pad = (f"sine=f=220:d={total},volume=0.035[a0];sine=f=330:d={total},volume=0.025[a1];"
           f"sine=f=277:d={total},volume=0.02[a2];")
    fc = pad + "".join(f"{p_}[e{i}];" for i, p_ in enumerate(parts))
    labels = "[a0][a1][a2]" + "".join(f"[e{i}]" for i in range(len(parts)))
    fc += f"{labels}amix=inputs={3+len(parts)}:normalize=0,afade=t=in:d=0.5,afade=t=out:st={max(total-0.8,0)}:d=0.8,aformat=channel_layouts=stereo[aout]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-filter_complex", fc, "-map", "0:v", "-map", "[aout]",
                    "-c:v", "libx264", "-preset", "slow", "-crf", "23", "-pix_fmt", "yuv420p", "-r", str(FPS),
                    "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-t", f"{total}", "-movflags", "+faststart", out], check=True)
    print(f"OK {out} {total:.1f}s {os.path.getsize(out)/1e6:.2f} MB")

if __name__ == "__main__":
    main()
