# Video Studio

استوديو فيديو بالكود لـ Claude Code: محركات Remotion وHyperFrames وBlender/Baku، و14 مهارة إنتاج عربية، وبوابتا فحص آليتان.

## التثبيت على أي جهاز
```bash
git clone https://github.com/zoyasabbourconsulting-code/hifz && cd hifz/video-studio
bash install.sh --all      # أو --skills للمهارات فقط
```
ابدأ جلسة Claude Code جديدة واطلب الفيديو بكلامك العادي. المثبّت لا يحذف أي مهارة أو إعداد، ويحفظ نسخة من CLAUDE.md قبل أول تعديل باسم `CLAUDE.md.before-video-studio`.
المتطلبات: Node 22.19+، وffmpeg، وPython 3.13 لـ Blender. على Windows شغّله من Git Bash (لم يُختبر هناك).

## المحتوى
| المسار | الوظيفة |
|---|---|
| `skills/video-*` | المهارات الـ14. المدخل: `video-project-orchestrator` |
| `skills/video-project-orchestrator/scripts/vstudio.py` | `doctor` · `new` · `check` · `sheet` · `qa` · `transcribe` |
| `CLAUDE.video.md` | القسم الذي يُضاف إلى `~/.claude/CLAUDE.md` |
| `demo/` | فيديو الاختبار «خـــط» بكل مصادره |

## إعادة رندر فيديو الاختبار
```bash
cd demo && npm ci
PY=~/video-studio/venv/bin/python
$PY blender/scene.py public/blank 0 0 --spp 24 --only 104 --blank
$PY blender/scene.py public/plates 104 299 --spp 10 --dq FAST --jpg     # نحو 30 دقيقة على 4 أنوية بلا GPU، ويُستأنف إن توقف
npx remotion render Khatt out/khatt.mp4 --codec h264 --crf 16 --color-space bt709 --muted
```

## التراخيص
Remotion مجاني للأفراد والمؤسسات حتى 3 أشخاص، وأكبر من ذلك يحتاج رخصة شركة. HyperFrames ‏Apache-2.0، وBlender ‏GPL (لا يقيّد الفيديو الناتج)، وGSAP برخصته المجانية، والخطوط OFL 1.1.
