#!/data/data/com.termux/files/usr/bin/bash
# تسطيب المحمّل على أندرويد (Termux) — نفّذه مرة واحدة:  bash install-termux.sh
set -e
APP="$(cd "$(dirname "$0")" && pwd)"
echo "▶ تحديث الحزم وتسطيب بايثون و ffmpeg..."
pkg update -y && pkg install -y python ffmpeg
echo "▶ إذن الوصول لذاكرة الموبايل (وافق على الرسالة اللي هتظهر)..."
termux-setup-storage || true
sleep 3
echo "▶ تسطيب محرك التحميل yt-dlp..."
pip install -U yt-dlp

# زرار "مشاركة" من يوتيوب/فيسبوك -> Termux = تحميل فوري
mkdir -p ~/bin
cat > ~/bin/termux-url-opener <<EOS
#!/data/data/com.termux/files/usr/bin/bash
URL="\$1"
if curl -s -m 2 http://127.0.0.1:8765/api/settings >/dev/null; then
  curl -s -X POST http://127.0.0.1:8765/api/download -H 'Content-Type: application/json' \\
       -d "{\"url\": \"\$URL\"}" >/dev/null && echo "✔ اتضاف للتنزيلات: \$URL"
else
  python "$APP/server.py" "\$URL"
fi
sleep 2
EOS
chmod +x ~/bin/termux-url-opener

# أمر مختصر لتشغيل الواجهة
cat > ~/bin/vd <<EOS
#!/data/data/com.termux/files/usr/bin/bash
termux-open-url http://127.0.0.1:8765 2>/dev/null &
python "$APP/server.py" "\$@"
EOS
chmod +x ~/bin/vd
grep -q 'HOME/bin' ~/.bashrc 2>/dev/null || echo 'export PATH="$HOME/bin:$PATH"' >> ~/.bashrc

echo ""
echo "✔ خلصنا! من دلوقتي:"
echo "   • اكتب  vd  في Termux عشان تفتح الواجهة"
echo "   • أو من يوتيوب/فيسبوك: مشاركة ← Termux  والفيديو يتحمّل على طول"
echo "   • الملفات في:  Download/VideoDownloader"
