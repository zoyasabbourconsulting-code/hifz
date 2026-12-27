---
name: video-sound-design
description: Sound design, music sync and mixing - تصميم الصوت، مؤثرات صوتية، موسيقى، مزج وماسترينج ومزامنة مع الحركة. Use only when the user supplies or asks for sound, music or effects, or when a mix has clicks, masking or wrong loudness.
---

# تصميم الصوت والمزج

الافتراضي **صامت**. لا تضف صوتًا لم يُعطَ أو يُطلب.
**يدخل:** ملفات مرخّصة أو مقدمة من المستخدم، وcues.json. **يخرج:** `production/sound-map.json` [{file, licence, t, gain_db, event}]، ومسارات منفصلة، وmix.wav.

## الخطوات
1. سجّل مصدر ورخصة كل ملف قبل استخدامه. بلا رخصة = لا يدخل.
2. خريطة الأحداث: لكل صوت حدث مرئي وفريم. صوت بلا حدث يُحذف.
3. إن طُلبت مؤثرات ولم يوجد ملف: ولّدها إجرائيًا بـ ffmpeg أو numpy (نبرة، ضوضاء مفلترة، نقر). هي أصلية ومجانية.
4. الطبقات: صوت المتحدث ← مؤثر الحدث ← جو المكان ← موسيقى. لكل واحدة مساحة ترددية.
5. المزامنة: قمة المؤثر على فريم التلامس. الـ whoosh تنتهي قمته مع نهاية الحركة. الموسيقى: القطع على الضربة، `frame = round(i*fps*60/BPM)` من الرقم مباشرة لا بالتراكم.
6. المزج: الكلام مرجع، والموسيقى تحته 14–20dB مع ducking (هجوم 20ms، عودة 300ms). تلاشٍ 5–10ms على كل قطع.
7. الماستر: −14 LUFS وذروة ≤ −1 dBTP، بمرورين.

```bash
ffmpeg -i voice.wav -i music.wav -filter_complex "[1]volume=-8dB[m];[m][0]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=300[d];[0][d]amix=inputs=2:normalize=0,alimiter=limit=0.89" mix.wav
ffmpeg -i mix.wav -af loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json -f null -   # المرور الأول: قياس، ثم مرّر القيم المقاسة في الثاني
```

## قواعد الجودة
- الصمت أداة: 0.2–0.5ث قبل الذروة أقوى من مؤثر إضافي.
- لا مؤثر واحد يتكرر على كل حركة.
- صوت المتحدث الأصلي لا يُبدّل ولا يُعاد توليده.
- الخدمات المدفوعة أو بحساب (HeyGen، ElevenLabs…) بموافقة صريحة فقط.

## اختبار قبول
- [ ] `vstudio.py qa`: المستوى، الذروة، المدة، ولا صمت غير مخطط.
- [ ] قمة كل مؤثر على بعد ≤ 1 فريم من حدثه. اطبع الجدول.
- [ ] كل صف في sound-map.json له licence.
- [ ] استمع أو افحص الطيف (`showspectrumpic`) عند كل قطع: لا نقرات عمودية.
