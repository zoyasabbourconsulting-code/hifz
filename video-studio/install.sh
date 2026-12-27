#!/usr/bin/env bash
# Video Studio installer. Safe to run again: it never deletes or replaces a skill, setting or project it did not create.
#   bash install.sh              skills + engines + Blender module + fonts
#   bash install.sh --skills     skills and CLAUDE.md section only (seconds)
#   bash install.sh --masri      Egyptian Arabic voice (about 9 GB, needs uv; run --all first)
#   bash install.sh --all        also the Whisper model (up to 1.6 GB download) and Baku (Linux x64, signed release)
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLAUDE="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"; STUDIO="${VIDEO_STUDIO_HOME:-$HOME/video-studio}"; MODE="${1:-}"
export DISABLE_TELEMETRY=1 DO_NOT_TRACK=1 HYPERFRAMES_NO_TELEMETRY=1
say() { printf '\n== %s\n' "$*"; }
command -v node >/dev/null || { echo "Node.js 22.19+ is required: https://nodejs.org"; exit 1; }
mkdir -p "$CLAUDE/skills" "$STUDIO/engines" "$STUDIO/models" "$STUDIO/projects"

say "Custom video-* skills -> $CLAUDE/skills"
for s in "$HERE"/skills/video-*; do
  n="$(basename "$s")"; d="$CLAUDE/skills/$n"
  if [ -e "$d" ] && [ ! -e "$d/.video-studio" ]; then echo "kept your own $n"; continue; fi
  mkdir -p "$d"; cp -R "$s/." "$d/"; touch "$d/.video-studio"; echo "ok $n"
done

say "Video section in $CLAUDE/CLAUDE.md"
node - "$CLAUDE/CLAUDE.md" "$HERE/CLAUDE.video.md" <<'JS'
const fs=require('fs');const [,,p,s]=process.argv;const sec=fs.readFileSync(s,'utf8').trim();
let t=fs.existsSync(p)?fs.readFileSync(p,'utf8'):'';const re=/<!-- video-studio:start -->[\s\S]*?<!-- video-studio:end -->/;
if(t&&!fs.existsSync(p+'.before-video-studio'))fs.writeFileSync(p+'.before-video-studio',t);
t=re.test(t)?t.replace(re,()=>sec):(t.trim()?t.trimEnd()+'\n\n':'')+sec+'\n';fs.writeFileSync(p,t);console.log('ok, other instructions untouched');
JS

# Egyptian voice: about 9 GB, so only on request (install.sh --masri)
if [ "$MODE" = --masri ]; then
  D="$STUDIO/models/namaa-egyptian-tts"; mkdir -p "$D"
  [ -x "$STUDIO/venv-tts/bin/python" ] || uv venv -q --python 3.11 "$STUDIO/venv-tts"
  uv pip install -q --python "$STUDIO/venv-tts/bin/python" chatterbox-tts==0.1.7 'setuptools<81'
  get() { [ -s "$D/$2" ] || { curl -fsSL --retry 5 --retry-all-errors -o "$D/$2.part" "https://huggingface.co/$1/resolve/main/$2" && mv "$D/$2.part" "$D/$2"; }; }
  for f in conds.pt s3gen.safetensors t3_mtl23ls_v2.safetensors ve.safetensors; do get NAMAA-Space/NAMAA-Egyptian-TTS $f; done
  get ResembleAI/chatterbox grapheme_mtl_merged_expanded_v1.json
  echo "Egyptian voice ready"; exit 0
fi

say "Official skills (only the ones that are missing)"
cd "$STUDIO"
add() { repo="$1"; shift; miss=(); for s in "$@"; do [ -e "$CLAUDE/skills/$s" ] || miss+=("$s"); done
  if [ ${#miss[@]} -eq 0 ]; then echo "present: $repo"; else npx -y skills add "$repo" --skill "${miss[@]}" -g -a claude-code -y >/dev/null && echo "installed from $repo: ${miss[*]}"; fi; }
add remotion-dev/skills remotion-best-practices remotion-captions remotion-create remotion-docs remotion-elements remotion-interactivity remotion-license remotion-maps remotion-markup remotion-multimedia remotion-render remotion-saas remotion-studio remotion-upgrade
add heygen-com/hyperframes hyperframes hyperframes-cli hyperframes-registry media-use remotion-to-hyperframes reverse-any-video style-sampling
add anthropics/skills frontend-design canvas-design algorithmic-art brand-guidelines theme-factory skill-creator slack-gif-creator web-artifacts-builder
if [ "$MODE" = --skills ]; then say "Done (skills only)"; exit 0; fi

say "Engines"
R="$STUDIO/engines/remotion"
if [ ! -d "$R/node_modules/remotion" ]; then
  mkdir -p "$R/src" "$R/public"; cp "$HERE/demo/package.json" "$HERE/demo/package-lock.json" "$HERE/demo/tsconfig.json" "$HERE/demo/remotion.config.ts" "$R/"
  [ -e "$R/src/index.ts" ] || cp "$HERE"/template/src/* "$R/src/"
  (cd "$R" && npm ci --no-audit --no-fund >/dev/null)
fi
npm_dir() { d="$STUDIO/$1"; shift; mkdir -p "$d"; [ -e "$d/package.json" ] || (cd "$d" && npm init -y >/dev/null); (cd "$d" && npm i --no-audit --no-fund "$@" >/dev/null); }
[ -d "$STUDIO/engines/hf/node_modules/hyperframes" ] || npm_dir engines/hf hyperframes@0.10.79
[ -d "$STUDIO/engines/extras/node_modules/three" ] || npm_dir engines/extras three@0.188.0 gsap@3.15.1 lottie-web@5.13.0 animejs@5.1.0 @motion-canvas/core@3.17.2 @motion-canvas/2d@3.17.2
[ -d "$STUDIO/fonts/node_modules/@fontsource-variable/alexandria" ] || npm_dir fonts @fontsource-variable/alexandria @fontsource-variable/readex-pro @fontsource/cairo @fontsource/ibm-plex-sans-arabic @fontsource/reem-kufi @fontsource/amiri @fontsource/space-grotesk

say "Python tools (Blender as a module needs Python 3.13)"
PY="$(command -v python3.13 || command -v python3 || true)"
if [ -n "$PY" ] && [ ! -d "$STUDIO/venv" ]; then "$PY" -m venv "$STUDIO/venv"; fi
if [ -n "$PY" ]; then
  VP="$STUDIO/venv/bin/python"; [ -x "$VP" ] || VP="$STUDIO/venv/Scripts/python.exe"
  "$VP" -m pip install -q --disable-pip-version-check pillow numpy fonttools brotli uharfbuzz sherpa-onnx faster-whisper piper-tts || echo "WARN: some Python tools failed"
  "$VP" -m pip install -q --disable-pip-version-check bpy==5.3.1 || echo "WARN: no Blender module for this Python; install Python 3.13 and rerun"
fi

(cd "$R" && NODE_USE_ENV_PROXY=1 npx remotion browser ensure >/dev/null 2>&1) || echo "note: Remotion's browser not downloaded; set REMOTION_BROWSER to an installed headless Chrome"

if [ "$MODE" = --all ]; then
  FW="$STUDIO/models/faster-whisper-large-v3-turbo"
  if [ ! -f "$FW/model.bin" ]; then say "Whisper large-v3-turbo (word timing; needs huggingface.co)"
    HF_HUB_DISABLE_XET=1 HF_HUB_DISABLE_TELEMETRY=1 "$VP" -c "import sys; from faster_whisper import download_model; download_model('large-v3-turbo', output_dir=sys.argv[1])" "$FW" >/dev/null 2>&1 || { rm -rf "$FW"; echo "note: not available, using Whisper small"; }
  fi
  if [ ! -f "$FW/model.bin" ] && [ ! -d "$STUDIO/models/sherpa-onnx-whisper-small" ]; then say "Whisper small"
    (cd "$STUDIO/models" && curl -fSL -o w.tar.bz2 https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-whisper-small.tar.bz2 && tar xjf w.tar.bz2 && rm w.tar.bz2); fi
  if [ ! -d "$STUDIO/models/vits-piper-ar_JO-kareem-medium" ]; then say "Arabic voice"
    (cd "$STUDIO/models" && curl -fsSL -o v.tar.bz2 https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/vits-piper-ar_JO-kareem-medium.tar.bz2 && tar xjf v.tar.bz2 && rm v.tar.bz2) || echo "WARN: Arabic voice not installed"; fi
  if [ "$(uname -s)-$(uname -m)" = Linux-x86_64 ] && ! command -v ba >/dev/null && [ ! -e "$HOME/.local/bin/ba" ]; then say "Baku 0.7.5 (its own installer, signature checked)"
    T="$(mktemp -d)"; GIT_LFS_SKIP_SMUDGE=1 git clone -q --depth 1 --branch v0.7.5 https://github.com/anomalyco/baku "$T/baku"; mkdir "$T/i"
    if (cd "$T/baku" && bash .github/release/render-install.sh "$T/i/install.sh") && sh "$T/i/install.sh" --version 0.7.5; then
      [ -e "$CLAUDE/skills/baku" ] || cp -R "$HOME/.local/share/baku/current/skills/baku" "$CLAUDE/skills/baku"
    else echo "WARN: Baku not installed (needs zstd and OpenSSL 3)"; fi; rm -rf "$T"; fi
fi
say "Check"; "$PY" "$CLAUDE/skills/video-project-orchestrator/scripts/vstudio.py" doctor || true
echo; echo "Start a new Claude Code session, then ask for a video."
