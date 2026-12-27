---
name: video-qa-rendering
description: Render and verify a video - رندر، تصدير، فحص جودة، كونتاكت شيت، FFprobe، فريمات سوداء أو مكررة أو مجمدة، مقاسات المنصات. Use before delivering any video, when exporting for Instagram, TikTok, YouTube or WhatsApp, or when a render looks or plays wrong.
---

# فحص الجودة والرندر

**يدخل:** مشروع مبني وstoryboard.json. **يخرج:** `out/*.mp4`، و`out/sheet-*.png`، و`production/qa-report.json`.

## الخطوات
1. رندر المعاينة بالمقاس الحقيقي.
   - Remotion: `npx remotion render <id> out/preview.mp4 --codec h264 --crf 18 --color-space bt709`. إن تعذّر تنزيل متصفح Remotion فاستخدم متصفحًا مثبتًا: `REMOTION_BROWSER=<path>` (يقرأه remotion.config.ts في القالب). `vstudio.py doctor` يطبع المسار.
   - HyperFrames: `npx hyperframes check --json` ثم `render --quality delivery`.
   - فيلم صامت: `--muted` حتى لا يُضاف مسار صوت فارغ.
2. `vstudio.py sheet out/preview.mp4 .` ثم **افتح الصورتين فعلًا**.
3. افتح بالحجم الكامل: أول فريم، كل انتقال، كل نص عربي، وآخر فريم.
4. اكتب نقدًا مرتبًا: ما الذي يكسر الفهم؟ ثم ما الذي يكسر الجمال؟ ثم ما الذي يكسر التقنية؟ أصلح وأعد.
5. `vstudio.py qa out/preview.mp4 .` حتى صفر FAIL.
6. بعد الموافقة: الرندر النهائي بـ crf أقل، ثم أعد 2 و5 على **الملف النهائي نفسه**.

| المنصة | المقاس | fps | ملاحظات |
|---|---|---|---|
| Reels / TikTok / Shorts | 1080×1920 | 30 | H.264 yuv420p، ‏10–16Mbps، faststart |
| فيد | 1080×1350 | 30 | البطل وسط 1080×1080 |
| YouTube | 1920×1080 | 30/60 | crf 16–18 |
| WhatsApp | 1080×1920 | 30 | ≤ 16MB عمليًا، crf 23–26 |

تغيير المقاس = إعادة تكوين المشهد، لا قص ولا تمديد.

## قائمة النظر
حروف عربية متصلة وباتجاهها · لا عنصر مقصوص أو خارج الأمان · لا فريم أسود أو مكرر · لا قفزة موضع أو لون عند الانتقال · الظلال باتجاه واحد · الشخصية نفسها في كل لقطة · الكابشن لا يغطي البطل · أول فريم يصلح غلافًا · آخر فريم مستقر.

## قواعد الجودة
- النجاح التقني لا يعني جودة بصرية، والعكس. الاثنان مطلوبان.
- WARN يُشرح في التقرير. FAIL يوقف التسليم.
- لا ترفع حدًّا في الأداة ليمر الفحص. ثبات مقصود يُسجَّل في `allowed_holds` بسببه.

## مثال
`FAIL no unplanned frozen frames - [(3.1, 3.9)]` ← افتح 93–117: الكاميرا وقفت قبل الحركة التالية. ابدأ التالية 12 فريمًا أبكر، ولا تُضف الفترة للقائمة.

## اختبار قبول
- [ ] `qa-report.json`: `"passed": true` على الملف المسلَّم نفسه.
- [ ] الصورتان فُتحتا، والنقد مكتوب في production-log.md.
- [ ] `ffmpeg -v error -i final.mp4 -f null -` بلا أي سطر.
