"""Choose the clearest take per line and join them.  usage: pick_takes.py WHISPER_DIR LINES.txt TAKES_DIR OUT.wav PACE GAP
Whisper tends to rewrite dialect as Modern Standard Arabic, so it is prompted in Egyptian; the score ranks takes, it is not an accuracy figure."""
import difflib, glob, json, os, re, subprocess, sys
import numpy as np, soundfile as sf
from faster_whisper import WhisperModel

mdl, src, takes, out, pace, gap = *sys.argv[1:5], float(sys.argv[5]), float(sys.argv[6])
lines = [x.strip() for x in open(src, encoding='utf-8') if x.strip()]
def norm(s):
    s = re.sub('[\u064b-\u065f\u0670\u0640]', '', s).translate(str.maketrans('أإآىةؤئ', 'ااايهوي'))
    return re.sub(r'[^\w]+', '', s)
def pcm(f):  # decoded with ffmpeg: faster-whisper's own reader breaks on some PyAV versions
    return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'], capture_output=True, check=True).stdout, np.float32)
W = WhisperModel(mdl, device='cpu', compute_type='int8', cpu_threads=os.cpu_count() or 4)
clips, report, at = [], [], 0.0
for i, line in enumerate(lines):
    best = None
    for f in sorted(glob.glob(f'{takes}/{i:02d}-*.wav')):
        segs, _ = W.transcribe(pcm(f), language='ar', condition_on_previous_text=False, temperature=0,
                               initial_prompt='كلام بالعامية المصرية: إزيك عامل إيه، دلوقتي هقولك ليه وإزاي، مش كده؟ ده اللي إحنا عايزينه.')
        heard = ' '.join(s.text.strip() for s in segs)
        s = difflib.SequenceMatcher(None, norm(line), norm(heard), autojunk=False).ratio()
        print(f'{os.path.basename(f)} {s:.2f} {heard}', flush=True)
        if best is None or s > best[0]: best = (s, f, heard)
    y, sr = sf.read(best[1]); n = int(.012*sr); y[:n] *= np.linspace(0, 1, n); y[-n:] *= np.linspace(1, 0, n)
    report.append(dict(line=line, take=os.path.basename(best[1]), match=round(best[0], 2), heard=best[2],
                       start=round(at/pace, 3), end=round((at+len(y)/sr)/pace, 3)))
    clips += [y, np.zeros(int(gap*sr))]; at += len(y)/sr + int(gap*sr)/sr
raw = out + '.raw.wav'; sf.write(raw, np.concatenate(clips[:-1]), sr)
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', raw, '-af', f'atempo={pace},loudnorm=I=-16:TP=-1.5', '-ar', '48000', out], check=True); os.remove(raw)
json.dump(report, open(os.path.splitext(out)[0]+'.lines.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
for r in report: print('PICK' if r['match'] >= .8 else 'WEAK', r['take'], r['match'], r['start'], r['end'], r['line'])
