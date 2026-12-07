#!/data/data/com.termux/files/usr/bin/bash
# =====================================================================
#  محمّل الفيديوهات — تسطيب بخطوة واحدة على Termux
#  الصق السطر ده في Termux ودوس Enter:
#  curl -fsSL https://raw.githubusercontent.com/zoyasabbourconsulting-code/hifz/ccr-26c40079-qzmb64/downloader/setup.sh | bash
# =====================================================================
# كله جوه دالة: bash يقرا السكربت كله الأول قبل ما يبدأ ينفّذ (مهم مع curl | bash)
main() {
set -e
BASE="${VD_BASE:-https://raw.githubusercontent.com/zoyasabbourconsulting-code/hifz/ccr-26c40079-qzmb64/downloader}"
APP="$HOME/video-downloader"
BIN="$HOME/bin"
PORT=8765

say()  { printf '\n\033[1;36m▶ %s\033[0m\n' "$*"; }
ok()   { printf '\033[1;32m✔ %s\033[0m\n' "$*"; }
fail() { printf '\n\033[1;31m✘ %s\033[0m\n' "$*"; exit 1; }

case "${PREFIX:-}" in *com.termux*) ;; *) fail "السكربت ده لـ Termux على أندرويد بس." ;; esac

say "1/5  تسطيب بايثون و ffmpeg (أول مرة بتاخد كام دقيقة)..."
export DEBIAN_FRONTEND=noninteractive
yes | pkg update -y -o Dpkg::Options::=--force-confnew </dev/null >/dev/null 2>&1 || true
pkg install -y -o Dpkg::Options::=--force-confnew python ffmpeg curl </dev/null \
  || fail "التسطيب فشل — اتأكد من النت وجرّب تاني نفس السطر."
ok "بايثون و ffmpeg جاهزين"

say "2/5  إذن الوصول لذاكرة الموبايل — لو ظهرت رسالة دوس (سماح / Allow)"
if [ ! -w /sdcard/Download ]; then
  termux-setup-storage </dev/null || true
  for _ in $(seq 60); do [ -w /sdcard/Download ] && break; sleep 1; done
fi
if [ -w /sdcard/Download ]; then ok "الملفات هتتحفظ في: Download/VideoDownloader"
else printf '⚠ ما اتسمحش بالذاكرة — الملفات هتتحفظ جوه Termux. نفّذ termux-setup-storage بعدين ووافق.\n'; fi

say "3/5  تسطيب محرك التحميل (yt-dlp)..."
python -m pip install -q -U yt-dlp </dev/null || fail "تسطيب yt-dlp فشل — جرّب تاني."
ok "yt-dlp $(python -c 'import yt_dlp;print(yt_dlp.version.__version__)')"

say "4/5  تنزيل البرنامج..."
mkdir -p "$APP" "$BIN"
for f in server.py index.html; do
  curl -fsSL "$BASE/$f" -o "$APP/$f.new" </dev/null || fail "مش قادر أنزّل $f — اتأكد من النت."
  mv "$APP/$f.new" "$APP/$f"
done
python -c "import ast,sys;ast.parse(open(sys.argv[1]).read())" "$APP/server.py" || fail "الملف نزل ناقص — جرّب تاني."
ok "البرنامج في: $APP"

say "5/5  تجهيز زرار المشاركة والتشغيل التلقائي..."
# --- vd: تشغيل/إيقاف/تحديث
cat > "$BIN/vd" <<EOS
#!/data/data/com.termux/files/usr/bin/bash
APP="$APP"; PORT=$PORT; BASE="$BASE"
running() { curl -s -m 2 -o /dev/null "http://127.0.0.1:\$PORT/api/settings"; }
start() {
  running && return 0
  termux-wake-lock 2>/dev/null || true   # عشان التحميل ما يقفش لما الشاشة تطفي
  nohup python "\$APP/server.py" --port \$PORT >"\$APP/server.log" 2>&1 &
  for _ in \$(seq 40); do running && return 0; sleep 0.25; done
  echo "✘ البرنامج ما اشتغلش. آخر سطور من السجل:"; tail -n 15 "\$APP/server.log"; return 1
}
stop() { pkill -f "\$APP/server.py" 2>/dev/null; termux-wake-unlock 2>/dev/null; echo "✔ اتقفل"; }
case "\$1" in
  start)  start ;;
  stop)   stop ;;
  update) T="\$(mktemp)"
          if curl -fsSL "\$BASE/setup.sh" -o "\$T"; then stop; bash "\$T"; else echo "✘ مش قادر أوصل للتحديث — اتأكد من النت (البرنامج لسه شغال زي ما هو)"; fi
          rm -f "\$T" ;;
  log)    tail -n 40 "\$APP/server.log" ;;
  *)      start && termux-open-url "http://127.0.0.1:\$PORT" ;;
esac
EOS
chmod +x "$BIN/vd"

# --- مشاركة لينك من يوتيوب/فيسبوك -> Termux
cat > "$BIN/termux-url-opener" <<EOS
#!/data/data/com.termux/files/usr/bin/bash
URL="\$1"; PORT=$PORT; APP="$APP"
echo "⬇ \$URL"
if curl -s -m 2 -o /dev/null "http://127.0.0.1:\$PORT/api/settings"; then
  # البرنامج شغال: ضيفه للقائمة وافتح الواجهة
  python - "\$URL" <<'PY'
import json, sys, urllib.request
req = urllib.request.Request("http://127.0.0.1:$PORT/api/download",
      json.dumps({"url": sys.argv[1]}).encode(), {"Content-Type": "application/json"})
urllib.request.urlopen(req, timeout=10)
PY
  echo "✔ اتضاف للتنزيلات"
  termux-open-url "http://127.0.0.1:\$PORT"
  sleep 1
else
  # البرنامج مقفول: حمّل هنا على طول وورّي التقدّم
  termux-wake-lock 2>/dev/null || true
  python "\$APP/server.py" "\$URL"
  termux-wake-unlock 2>/dev/null || true
  echo; read -r -t 8 -p "دوس Enter للقفل..." _ || true
fi
EOS
chmod +x "$BIN/termux-url-opener"

# --- لما تفتح Termux: البرنامج يشتغل والواجهة تفتح لوحدها
touch "$HOME/.bashrc"
sed -i '/# >>> video-downloader >>>/,/# <<< video-downloader <<</d' "$HOME/.bashrc"
cat >> "$HOME/.bashrc" <<'EOS'
# >>> video-downloader >>>
export PATH="$HOME/bin:$PATH"
if [ -z "$VD_NO_AUTOSTART" ] && [ -x "$HOME/bin/vd" ]; then
  vd && printf '\n⬇ محمّل الفيديوهات شغال: http://127.0.0.1:8765\n   vd = افتح الواجهة | vd update = تحديث | vd stop = إيقاف\n\n'
fi
# <<< video-downloader <<<
EOS
ok "جاهز"

pkill -f "$APP/server.py" 2>/dev/null || true
sleep 0.5
"$BIN/vd"
printf '\n\033[1;32m════════════ خلصنا ✔ ════════════\033[0m\n'
printf '• الواجهة اتفتحت في المتصفح — الصق أي لينك ودوس ⬇\n'
printf '• أو من يوتيوب/فيسبوك: مشاركة ← Termux  ويتحمّل على طول\n'
printf '• بعد كده: افتح Termux بس، والبرنامج يفتح لوحده\n'
printf '• الفيديوهات في: Download/VideoDownloader (وبتظهر في المعرض)\n\n'
}
main "$@"
