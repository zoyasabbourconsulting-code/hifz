#!/usr/bin/env python3
"""vstudio - production checks shared by the video-* skills. Standard library + ffmpeg only
(transcribe also needs the studio venv).

  vstudio.py doctor
  vstudio.py new DIR [--format reel|square|wide|portrait45] [--seconds 20] [--engine remotion|hyperframes|blender]
  vstudio.py check DIR                  storyboard + visual DNA + Arabic/RTL source lint (gate before building)
  vstudio.py sheet VIDEO DIR            contact sheets: every shot, and frames around every transition
  vstudio.py qa VIDEO DIR               technical gate on a real render; writes production/qa-report.json
  vstudio.py transcribe AUDIO OUT.json [--lang ar]
  vstudio.py say TEXT.txt OUT.wav [--voice masri|fusha] [--pace 1.05] [--energy .65] [--takes 3]
      masri: Egyptian dialect, one sentence per line, clearest take kept; fusha: plain MSA, add tashkeel
Exit code 0 = passed, 1 = a check failed, 2 = usage or missing tool."""
import argparse, glob, json, math, os, re, shutil, subprocess, sys

STUDIO = os.environ.get('VIDEO_STUDIO_HOME', os.path.expanduser('~/video-studio'))
FORMATS = {'reel': (1080, 1920), 'square': (1080, 1080), 'wide': (1920, 1080), 'portrait45': (1080, 1350)}
AR = re.compile(r'[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]')

def run(cmd): return subprocess.run(cmd, capture_output=True, text=True)
def load(d, name):
    p = os.path.join(d, 'production', name)
    if not os.path.exists(p): sys.exit(f'missing {p}')
    return json.load(open(p, encoding='utf-8'))

class Report:
    def __init__(s): s.rows = []
    def add(s, ok, name, detail=''):
        s.rows.append({'ok': ok, 'check': name, 'detail': str(detail)})
        print(('PASS ' if ok else 'WARN ' if ok is None else 'FAIL ') + name + (f' - {detail}' if detail else ''))
    def failed(s): return any(r['ok'] is False for r in s.rows)

# ---------------------------------------------------------------- doctor
def doctor(_):
    r = Report()
    for c, a in [('node', '-v'), ('npm', '-v'), ('ffmpeg', '-version'), ('ffprobe', '-version')]:
        p = shutil.which(c); r.add(bool(p), c, run([c, a]).stdout.split('\n')[0] if p else 'not on PATH')
    py = venv_python()
    for mod, code in [('Blender bpy', 'import bpy;print(bpy.app.version_string)'), ('sherpa-onnx (Whisper)', 'import sherpa_onnx;print("ok")')]:
        x = run([py, '-c', code]) if py else None
        r.add(True if x and x.returncode == 0 else None, mod, x.stdout.strip().split('\n')[-1] if x and x.returncode == 0 else 'optional, not available')
    r.add(True if whisper_model() else None, 'Whisper model', whisper_model() or 'none')
    ba = shutil.which('ba') or os.path.expanduser('~/.local/bin/ba')
    r.add(True if os.path.exists(ba) else None, 'Baku', run([ba, '--version']).stdout.strip() if os.path.exists(ba) else 'optional, not installed')
    for e, pk in [('remotion', 'remotion'), ('hf', 'hyperframes'), ('extras', 'three')]:
        p = os.path.join(STUDIO, 'engines', e, 'node_modules', pk, 'package.json')
        r.add(os.path.exists(p), f'engine {pk}', json.load(open(p))['version'] if os.path.exists(p) else 'run install.sh')
    r.add(bool(browser()), 'headless browser', browser() or 'run: npx remotion browser ensure')
    return r.failed()
def venv_python():
    for p in ('venv/bin/python', 'venv/Scripts/python.exe'):
        p = os.path.join(STUDIO, p)
        if os.path.exists(p): return p
def whisper_model():
    # a faster-whisper model gives measured word times, so it wins over the sherpa-onnx one
    m = sorted(glob.glob(os.path.join(STUDIO, 'models', 'faster-whisper-*', 'model.bin')))
    if m: return os.path.dirname(m[-1])
    m = sorted(glob.glob(os.path.join(STUDIO, 'models', 'sherpa-onnx-whisper-*'))); return m[0] if m else None
def browser():
    c = [os.environ.get('REMOTION_BROWSER')] + sorted(glob.glob(os.path.join(STUDIO, 'engines/remotion/node_modules/.remotion/**/chrome-headless-shell*'), recursive=True)) \
        + sorted(glob.glob('/opt/pw-browsers/chromium_headless_shell-*/*/chrome-headless-shell'))
    return next((x for x in c if x and os.path.isfile(x)), None)

# ---------------------------------------------------------------- new
def new(a):
    d = os.path.abspath(a.dir); p = os.path.join(d, 'production')
    if os.path.exists(os.path.join(p, 'storyboard.json')): sys.exit(f'{p} already holds a production; nothing changed')
    os.makedirs(p, exist_ok=True); os.makedirs(os.path.join(d, 'out'), exist_ok=True); os.makedirs(os.path.join(d, 'assets'), exist_ok=True)
    w, h = FORMATS[a.format]
    W = lambda n, t: open(os.path.join(p, n), 'w', encoding='utf-8').write(t)
    W('brief.md', '# Brief\n\n- Goal:\n- Audience:\n- One message:\n- Feeling:\n- Platform / format:\n- Audio (silent | voice | music):\n- Supplied files and their permission:\n- Assumptions made:\n')
    W('production-log.md', '# Production log\n\n| Decision | Choice | Why | Rejected |\n|---|---|---|---|\n\n## Critique rounds\n')
    W('dna.json', json.dumps({'palette': {'bg': '#000000', 'ink': '#ffffff', 'accent': '#ffffff'}, 'text_pairs': [['ink', 'bg']],
        'fonts': {'arabic': '', 'latin': '', 'licence': ''}, 'min_text_px': 44, 'materials': '', 'light': '', 'motion_rule': '', 'never': []}, ensure_ascii=False, indent=2))
    W('storyboard.json', json.dumps({'format': {'width': w, 'height': h, 'fps': 30, 'seconds': a.seconds, 'audio': 'silent'}, 'allowed_holds': [],
        'shots': [{'id': 'S1', 'start': 0, 'end': a.seconds, 'purpose': '', 'visual': '', 'engine': a.engine, 'text': [],
                   'motion': [{'element': '', 'action': '', 'reason': ''}], 'transition_out': None}]}, ensure_ascii=False, indent=2))
    print(f'created {p}')
    if a.engine == 'remotion':
        t = os.path.join(STUDIO, 'engines', 'remotion')
        if os.path.exists(t):
            for n in ('package.json', 'package-lock.json', 'tsconfig.json', 'remotion.config.ts', 'src', 'public'):
                s, q = os.path.join(t, n), os.path.join(d, n)
                if os.path.exists(s) and not os.path.exists(q): (shutil.copytree if os.path.isdir(s) else shutil.copy)(s, q)
            print('Remotion scaffold copied; next: npm ci')
    return False

# ---------------------------------------------------------------- check
def lum(h):
    h = h.lstrip('#'); c = [int(h[i:i+2], 16)/255 for i in (0, 2, 4)]
    c = [x/12.92 if x <= .03928 else ((x+.055)/1.055)**2.4 for x in c]; return .2126*c[0]+.7152*c[1]+.0722*c[2]
def contrast(a, b): x, y = sorted((lum(a), lum(b)), reverse=True); return (x+.05)/(y+.05)
def check_dna(r, n):
    pal = n['palette']; r.add(len(pal) <= 6, 'palette is restrained', f'{len(pal)} colours')
    for a, b in n.get('text_pairs', []):
        c = contrast(pal.get(a, a), pal.get(b, b)); r.add(c >= 4.5, f'contrast {a} on {b}', f'{c:.1f}:1')
    f = n['fonts']; r.add(bool(f.get('licence')), 'font licence recorded', f.get('licence') or 'empty')
    r.add(n.get('min_text_px', 0) >= 36, 'minimum text size', n.get('min_text_px'))
    r.add(bool(n.get('light')) and bool(n.get('motion_rule')), 'light and motion rule are written')
def check_story(r, s):
    f, sh = s['format'], s['shots']; e = 1/f['fps']
    r.add(abs(sh[0]['start']) < e and abs(sh[-1]['end']-f['seconds']) < e, 'shots cover the whole film', f"{sh[0]['start']}-{sh[-1]['end']} of {f['seconds']} s")
    gaps = [f"{a['id']}>{b['id']}" for a, b in zip(sh, sh[1:]) if abs(a['end']-b['start']) > e]
    r.add(not gaps, 'no gap or overlap between shots', gaps or '')
    bad = [x['id'] for x in sh if not x.get('purpose') or not x.get('visual')]; r.add(not bad, 'every shot has a purpose and a visual', bad or '')
    bad = [x['id'] for x in sh if not x.get('motion') or any(not m.get('reason') for m in x['motion'])]
    r.add(not bad, 'every motion has a reason', bad or '')
    tr = [x.get('transition_out') for x in sh[:-1]]
    r.add(all(t and t.get('type') and t.get('reason') for t in tr), 'every transition has a type and a reason')
    k = [t['type'] for t in tr if t]
    if len(k) >= 3: top = max(set(k), key=k.count); r.add(k.count(top)/len(k) <= .5, 'transitions vary', f'{top} used {k.count(top)}/{len(k)}')
    for x in sh:
        for t in x.get('text', []):
            need = .5+.3*len(t['string'].split()); have = t['out']-t['in']
            r.add(have >= need-e, f"reading time {x['id']} \"{t['string'][:28]}\"", f'{have:.1f} s, needs {need:.1f} s')
            r.add(t['in'] >= -e and t['out'] <= f['seconds']+e, f"text inside the film {x['id']}")
def lint_rtl(r, d):
    hits, files = [], 0
    for root, ds, fs in os.walk(d):
        ds[:] = [x for x in ds if x not in ('node_modules', 'out', 'production', '.git', 'build', 'renders')]
        for n in fs:
            if not n.endswith(('.tsx', '.ts', '.jsx', '.js', '.html', '.css')): continue
            t = open(os.path.join(root, n), encoding='utf-8', errors='ignore').read(); files += 1
            if not AR.search(t): continue
            if 'rtl' not in t: hits.append(f'{n}: Arabic text without an rtl direction')
            if re.search(r"\.split\(\s*(''|\"\")\s*\)|Array\.from\(\s*(text|word|str)", t): hits.append(f'{n}: splits text by character; Arabic letters will disconnect')
            for m in re.finditer(r'letter-?[sS]pacing\s*:\s*[\'"]?(-?[\d.]+)', t):
                if float(m[1]) and 'latin-only' not in t[max(0, m.start()-120):m.end()+80]: hits.append(f'{n}: letter-spacing in a file with Arabic (mark Latin rules with a latin-only comment)')
    r.add(not hits, 'Arabic / RTL source lint', '; '.join(hits) or f'{files} files')
def check(a):
    r = Report(); check_dna(r, load(a.dir, 'dna.json')); check_story(r, load(a.dir, 'storyboard.json')); lint_rtl(r, a.dir); return r.failed()

# ---------------------------------------------------------------- render inspection
def probe(v):
    x = run(['ffprobe', '-v', 'error', '-count_frames', '-show_streams', '-show_format', '-of', 'json', v])
    if x.returncode: sys.exit(x.stderr)
    j = json.loads(x.stdout); vs = next(s for s in j['streams'] if s['codec_type'] == 'video')
    return j, vs, next((s for s in j['streams'] if s['codec_type'] == 'audio'), None)
def frames_sheet(v, fr, cols, out, width=270):
    sel = '+'.join(f'eq(n\\,{n})' for n in fr); rows = math.ceil(len(fr)/cols)
    x = run(['ffmpeg', '-v', 'error', '-y', '-i', v, '-vf', f"select='{sel}',scale={width}:-2,tile={cols}x{rows}:padding=6:color=0x808080", '-frames:v', '1', '-fps_mode', 'passthrough', out])
    if x.returncode: sys.exit(x.stderr)
    print(out, 'frames', fr)
def sheet(a):
    s = load(a.dir, 'storyboard.json'); f = s['format']; fps = f['fps']; last = round(f['seconds']*fps)-1; o = os.path.join(a.dir, 'out'); os.makedirs(o, exist_ok=True)
    fr = sorted({min(last, max(0, round(fps*(x['start']+(x['end']-x['start'])*k)))) for x in s['shots'] for k in (.08, .36, .64, .94)})
    frames_sheet(a.video, fr, 4, os.path.join(o, 'sheet-shots.png'))
    cuts = [round(x['end']*fps) for x in s['shots'][:-1]]
    if cuts: frames_sheet(a.video, sorted({min(last, max(0, c+k)) for c in cuts for k in (-8, -4, -1, 1, 4, 8)}), 6, os.path.join(o, 'sheet-transitions.png'))
    return False
def qa(a):
    s = load(a.dir, 'storyboard.json'); f = s['format']; r = Report(); j, v, au = probe(a.video)
    r.add((v['width'], v['height']) == (f['width'], f['height']), 'frame size', f"{v['width']}x{v['height']}")
    n, m = map(int, v['r_frame_rate'].split('/')); r.add(abs(n/m-f['fps']) < .01, 'frame rate', f'{n/m:g}')
    want = round(f['seconds']*f['fps']); got = int(v['nb_read_frames']); r.add(got == want, 'decoded frame count', f'{got} of {want}')
    r.add(v['codec_name'] in ('h264', 'hevc') and v['pix_fmt'] in ('yuv420p', 'yuv420p10le'), 'plays on phones', f"{v['codec_name']} {v['pix_fmt']}")
    r.add(v.get('sample_aspect_ratio', '1:1') in ('1:1', 'N/A'), 'pixels are square (not stretched)', v.get('sample_aspect_ratio'))
    r.add(v.get('color_space') == 'bt709' or None, 'colour tagged bt709', v.get('color_space', 'untagged'))
    x = run(['ffmpeg', '-hide_banner', '-i', a.video, '-vf', 'blackdetect=d=0.03:pix_th=0.06:pic_th=0.98,freezedetect=n=-62dB:d=0.4', '-an', '-f', 'null', '-']).stderr
    black = re.findall(r'black_start:([\d.]+) black_end:([\d.]+)', x); r.add(not black, 'no black frames', black or '')
    fz = [(float(p), float(q)) for p, q in zip(re.findall(r'freeze_start: ([\d.]+)', x), re.findall(r'freeze_end: ([\d.]+)', x)+[str(f['seconds'])])]
    ok = lambda z: any(z[0] >= h[0]-.1 and z[1] <= h[1]+.1 for h in s.get('allowed_holds', []))
    r.add(not [z for z in fz if not ok(z)], 'no unplanned frozen frames', [z for z in fz if not ok(z)] or '')
    if f['audio'] == 'silent': r.add(au is None, 'silent as briefed', 'no audio stream' if au is None else 'has audio')
    else:
        r.add(au is not None, 'has audio')
        if au:
            e = run(['ffmpeg', '-hide_banner', '-i', a.video, '-af', 'ebur128=peak=true', '-vn', '-f', 'null', '-']).stderr
            L = float(re.findall(r'I:\s+(-?[\d.]+) LUFS', e)[-1]); T = float(re.findall(r'Peak:\s+(-?[\d.]+|-inf) dBFS', e)[-1])
            r.add(-17 <= L <= -13, 'loudness -17..-13 LUFS', L); r.add(T <= -1, 'true peak <= -1 dBTP', T)
            r.add(abs(float(au.get('duration', j['format']['duration']))-f['seconds']) < .1, 'audio length matches picture')
            q = run(['ffmpeg', '-hide_banner', '-i', a.video, '-af', 'silencedetect=n=-50dB:d=0.8', '-vn', '-f', 'null', '-']).stderr
            z = [(float(p), float(p2)) for p, p2 in re.findall(r'silence_start: ([\d.]+)[\s\S]*?silence_end: ([\d.]+)', q)]
            r.add(not [w for w in z if not ok(w)], 'no unplanned silence', z or '')
    json.dump({'video': os.path.abspath(a.video), 'passed': not r.failed(), 'checks': r.rows}, open(os.path.join(a.dir, 'production', 'qa-report.json'), 'w'), ensure_ascii=False, indent=1)
    return r.failed()

# ---------------------------------------------------------------- transcribe
def transcribe(a):
    py = venv_python()
    if py and not os.environ.get('VSTUDIO_CHILD'):
        return subprocess.run([py, os.path.abspath(__file__), *sys.argv[1:]], env={**os.environ, 'VSTUDIO_CHILD': '1'}).returncode != 0
    import numpy as np
    pcm = subprocess.run(['ffmpeg', '-v', 'error', '-i', a.audio, '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'], capture_output=True).stdout
    x = np.frombuffer(pcm, np.float32); dur = len(x)/16000
    lvl = 20*np.log10(max(float(np.sqrt(np.mean(x**2))), 1e-6))
    e = run(['ffmpeg', '-hide_banner', '-i', a.audio, '-af', f'silencedetect=n={lvl-18:.1f}dB:d=0.22', '-f', 'null', '-']).stderr
    st = [float(t) for t in re.findall(r'silence_start: (-?[\d.]+)', e)]; en = [float(t) for t in re.findall(r'silence_end: ([\d.]+)', e)]
    p, spans = 0.0, []
    for i, t in enumerate(st):
        if t-p > .12: spans.append([p, t])
        p = en[i] if i < len(en) else dur
    if dur-p > .12: spans.append([p, dur])
    m = whisper_model()
    if not m: sys.exit('no Whisper model under '+STUDIO+'/models')
    if os.path.exists(os.path.join(m, 'model.bin')):
        from faster_whisper import WhisperModel
        segs, _ = WhisperModel(m, device='cpu', compute_type='int8', cpu_threads=os.cpu_count() or 2).transcribe(
            np.array(x), language=a.lang, word_timestamps=True, vad_filter=True, condition_on_previous_text=False)
        phrases, words = [], []
        for q in segs:
            phrases.append({'start': round(q.start, 3), 'end': round(q.end, 3), 'text': q.text.strip()})
            words += [{'start': round(w.start, 3), 'end': round(w.end, 3), 'text': w.word.strip(), 'confidence': round(w.probability, 2)} for w in q.words]
        return write_transcript(a, dur, m, phrases, words, 'word times come from the model alignment; text and words under 0.6 confidence need a human read')
    import sherpa_onnx
    g = lambda k: sorted(glob.glob(os.path.join(m, k)))[0]
    R = sherpa_onnx.OfflineRecognizer.from_whisper(g('*encoder.int8.onnx'), g('*decoder.int8.onnx'), g('*tokens.txt'), language=a.lang, num_threads=os.cpu_count() or 2)
    phrases, words = [], []
    for s, t in spans:
        z = R.create_stream(); pad = .15; z.accept_waveform(16000, x[int(max(0, s-pad)*16000):int((t+pad)*16000)]); R.decode_stream(z)
        txt = z.result.text.strip(); ws = txt.split()
        if not ws: continue
        phrases.append({'start': round(s, 3), 'end': round(t, 3), 'text': txt})
        total = sum(len(w)+1 for w in ws); c = s
        for w in ws: d = (t-s)*(len(w)+1)/total; words.append({'start': round(c, 3), 'end': round(c+d, 3), 'text': w, 'estimated': True}); c += d
    return write_transcript(a, dur, m, phrases, words, 'phrase times are measured from the waveform; word times are estimated inside each phrase; text needs a human read')
def write_transcript(a, dur, m, phrases, words, note):
    json.dump({'duration': round(dur, 3), 'language': a.lang, 'engine': os.path.basename(m), 'phrases': phrases, 'words': words, 'note': note},
              open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'{len(phrases)} phrases, {len(words)} words, {dur:.1f} s -> {a.out}'); return not phrases

def say(a):
    if a.voice == 'masri':
        here, m = os.path.dirname(os.path.abspath(__file__)), os.path.join(STUDIO, 'models', 'namaa-egyptian-tts')
        py, w = os.path.join(STUDIO, 'venv-tts/bin/python'), os.path.join(STUDIO, 'models', 'faster-whisper-large-v3-turbo')
        if not (os.path.exists(py) and os.path.isdir(m) and os.path.isdir(w)): sys.exit('Egyptian voice missing; run install.sh --all, then install.sh --masri')
        takes = os.path.splitext(a.out)[0]+'-takes'
        for f in glob.glob(os.path.join(takes, '[0-9][0-9]-*.wav')): os.remove(f)
        x = run([py, os.path.join(here, 'masri_tts.py'), m, a.text, takes, str(a.takes), str(a.energy)])
        if x.returncode: sys.exit(x.stderr[-800:])
        x = run([venv_python(), os.path.join(here, 'pick_takes.py'), w, a.text, takes, a.out, str(a.pace), '0.16'])
        print(x.stdout if not x.returncode else x.stderr[-800:]); return bool(x.returncode)
    m = sorted(glob.glob(os.path.join(STUDIO, 'models', 'vits-piper-ar*', '*.onnx')))
    if not m or not venv_python(): sys.exit('no Arabic voice under '+STUDIO+'/models; run install.sh --all')
    x = run([venv_python(), '-m', 'piper', '-m', m[-1], '-i', a.text, '-f', a.out, '--length-scale', str(1/a.pace)])
    if x.returncode or not os.path.exists(a.out): sys.exit(x.stderr[-600:])
    print(run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', a.out]).stdout.strip(), 's ->', a.out); return False

if __name__ == '__main__':
    P = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); S = P.add_subparsers(dest='c', required=True)
    S.add_parser('doctor'); q = S.add_parser('new'); q.add_argument('dir'); q.add_argument('--format', choices=FORMATS, default='reel'); q.add_argument('--seconds', type=float, default=20); q.add_argument('--engine', default='remotion', choices=['remotion', 'hyperframes', 'blender'])
    q = S.add_parser('check'); q.add_argument('dir')
    for n in ('sheet', 'qa'): q = S.add_parser(n); q.add_argument('video'); q.add_argument('dir')
    q = S.add_parser('transcribe'); q.add_argument('audio'); q.add_argument('out'); q.add_argument('--lang', default='ar')
    q = S.add_parser('say'); q.add_argument('text'); q.add_argument('out'); q.add_argument('--pace', type=float, default=1.05); q.add_argument('--voice', choices=['masri', 'fusha'], default='masri'); q.add_argument('--energy', type=float, default=.65); q.add_argument('--takes', type=int, default=3)
    A = P.parse_args(); sys.exit(1 if globals()[A.c](A) else 0)
