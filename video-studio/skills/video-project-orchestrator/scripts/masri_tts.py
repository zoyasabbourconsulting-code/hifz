"""Egyptian Arabic takes with NAMAA-Egyptian-TTS (MIT) on Chatterbox (MIT), CPU.
usage: masri_tts.py MODEL_DIR LINES.txt OUT_DIR TAKES ENERGY   -> OUT_DIR/LL-T.wav, one line of text per clip"""
import os, sys
from pathlib import Path
import librosa, soundfile as sf, torch
from safetensors.torch import load_file
from chatterbox import mtl_tts as m

d, out, takes, energy = Path(sys.argv[1]), Path(sys.argv[3]), int(sys.argv[4]), float(sys.argv[5])
lines = [x.strip() for x in open(sys.argv[2], encoding='utf-8') if x.strip()]
out.mkdir(parents=True, exist_ok=True)
torch.set_num_threads(os.cpu_count() or 4)
ve = m.VoiceEncoder(); ve.load_state_dict(load_file(d/'ve.safetensors')); ve.eval()
t3 = m.T3(m.T3Config.multilingual()); t3.load_state_dict(load_file(d/'t3_mtl23ls_v2.safetensors')); t3.eval()
gen = m.S3Gen(); gen.load_state_dict(load_file(d/'s3gen.safetensors'), strict=False); gen.eval()
tts = m.ChatterboxMultilingualTTS(t3, gen, ve, m.MTLTokenizer(str(d/'grapheme_mtl_merged_expanded_v1.json')), 'cpu',
                                  conds=m.Conditionals.load(d/'conds.pt', map_location='cpu'))
for i, line in enumerate(lines):
    for t in range(takes):
        torch.manual_seed(100*i + t + 1)
        w = tts.generate(line, language_id='ar', exaggeration=energy, cfg_weight=.5).squeeze().numpy()
        w, _ = librosa.effects.trim(w, top_db=38)
        sf.write(out/f'{i:02d}-{t}.wav', w * .89 / max(abs(w).max(), 1e-6), tts.sr)
        print('take', i, t, round(len(w)/tts.sr, 2), flush=True)
