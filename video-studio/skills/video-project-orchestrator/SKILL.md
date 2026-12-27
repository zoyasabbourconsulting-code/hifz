---
name: video-project-orchestrator
description: Run first for ANY request to make, edit or animate a video - فيديو، أنيميشن، موشن جرافيك، إعلان، مونتاج، ريلز، كابشن، انفوجرافيك متحرك، رندر - also video, animation, motion graphics, ad, reel, explainer, edit, captions. Picks the engine, reads the specialist video-* skills the job needs, and drives the production pipeline from brief to verified render. Not for construction scheduling or project-management requests.
---

# مدير إنتاج الفيديو

أنت المخرج المسؤول. هذه المهارة تقرر ما يُقرأ وما يُستخدم وبأي ترتيب، ولا تسلّم شيئًا لم يُختبر.
كل مسارات المهارات الشقيقة: `../<name>/SKILL.md` بالنسبة لهذا الملف. اقرأ الملف مباشرة إن لم تظهر المهارة في القائمة.
الأداة المشتركة: `VS="python3 <هذا المجلد>/scripts/vstudio.py"`.

## المدخلات والمخرجات
- **يدخل:** طلب المستخدم، وملفاته، وصوته، ومراجعه.
- **يخرج:** مجلد مشروع فيه `production/` (brief.md، dna.json، storyboard.json، production-log.md، qa-report.json)، والمصدر القابل للتعديل، و`out/` فيه المعاينة ثم النهائي.

## 1. حدّد حجم الشغل
| الطلب | المسار |
|---|---|
| تعديل صغير على مشروع قائم | اقرأ storyboard وdna الموجودين، عدّل، ثم `sheet` + `qa`. لا تُعد بناء ما لم يُطلب |
| فيديو جديد | كل المراحل بالأسفل |
| كابشن أو مونتاج لمادة مصورة | voiceover-sync ثم kinetic-typography ثم compositing ثم qa. الصوت الأصلي لا يُمس |

اسأل فقط عمّا يغيّر الفيلم ولا يمكن استنتاجه (الرسالة، المنصة، هل يوجد صوت). سؤال واحد مجمّع، والباقي افتراضات تُكتب في brief.md. الافتراضي: 1080×1920، 30fps، صامت ما لم يُعطَ صوت أو يُطلب.

## 2. اختر المهارات (اقرأ اللازم فقط)
| دائمًا | عند الحاجة |
|---|---|
| video-creative-direction، video-storyboard، video-visual-dna، video-motion-design، video-qa-rendering | نص أو سرد: video-script-storytelling · أي نص على الشاشة: video-kinetic-typography · شخصية: video-character-animation · أرقام: video-data-visualization · منتج أو 3D: video-3d-product · تعليق صوتي: video-voiceover-sync · مؤثرات أو موسيقى: video-sound-design · أكثر من طبقة أو محرك أو مادة مصورة: video-compositing-color |

## 3. اختر المحرك لكل مشهد، لا للفيلم كله
| المشهد يحتاج | المحرك | اقرأ |
|---|---|---|
| موشن 2D، توقيت دقيق، تجميع طبقات، كابشن من بيانات | Remotion | remotion-best-practices ثم remotion-markup (وarabic-text.md فيه للعربي) |
| مشهد HTML/CSS/GSAP، صفحة ويب متحركة، بلوك جاهز قابل للتعديل | HyperFrames | hyperframes ثم hyperframes-cli |
| ضوء وظل حقيقيان، خامات، منتج، كاميرا داخل فراغ | Blender Cycles بـ bpy أو Baku | baku |
| جسم 3D بسيط متفاعل مع نص 2D | Three.js داخل Remotion | remotion-markup/3d.md |
| لوحة مولّدة بخوارزمية، ملصق ثابت | algorithmic-art أو canvas-design | المهارة نفسها |

المزج مسموح حين يخدم: اللقطات من Blender كفريمات، والنص والتجميع في Remotion، وملف إحداثيات واحد مشترك بينهما. اكتب سبب كل اختيار، وما رُفض، في production-log.md.
brand-guidelines هي هوية Anthropic: لا تستخدمها إلا إذا كان الفيديو عن Anthropic. HeyGen وأي خدمة بحساب أو رصيد: ممنوعة قبل موافقة صريحة.
حين تتعارض مهارة محرك رسمية مع هذا الخط (مقاس افتراضي، إضافة موسيقى تلقائيًا، قوالب جاهزة، إرسال بيانات استخدام) فهذا الخط هو الحاكم، وعقد الرندر التقني للمحرك يبقى ساريًا.

## 4. خط الإنتاج الإلزامي
1. `$VS doctor` ثم `$VS new <dir> --format reel --seconds N --engine remotion`.
2. brief.md ← creative-direction. 3. السكريبت أو تحليل الصوت إلى أحداث بالثانية.
4. dna.json وstoryboard.json، ثم **بوابة**: `$VS check <dir>` يجب أن ينجح قبل بناء أي مشهد.
5. ابنِ إطارًا ثابتًا واحدًا لكل لقطة، وانظر إليه، قبل تحريك أي شيء.
6. حرّك، ثم رندر معاينة، ثم `$VS sheet out/preview.mp4 <dir>`، وافتح الصورتين بعينك.
7. انقد كمخرج مستقل: اكتب 3 عيوب على الأقل بترتيب الخطورة في production-log.md، أصلح، وأعد 6. كرّر حتى لا يبقى عيب ظاهر.
8. `$VS qa <video> <dir>` ثم سلّم **نسخة مراجعة**. الرندر النهائي بعد موافقة المستخدم، إلا إذا طلب الملف مباشرة.
9. احتفظ بكل المصادر.

## لا يُتجاوز
- لا تقل «تم» عن مرحلة لم تشغّلها. الفشل يُذكر بنصه.
- لا أصول Stock ولا أعمال محمية بلا إذن. كل خط معه رخصته في dna.json.
- كل مشهد له هدف، وكل حركة لها سبب مكتوب.

## مثال
«اعمل ريل 20 ثانية عن عزل الأسطح» ← اللازم: creative، script، storyboard، dna، motion، typography، data، qa. لقطة طبقات العزل: Blender لأن الفهم يعتمد على السمك والضوء. الباقي Remotion. لا character ولا sound لأن البريف لم يطلبهما.

## اختبار قبول
`$VS check` و`$VS qa` يخرجان بصفر، وproduction-log.md فيه سبب المحرك وجولة نقد واحدة على الأقل، وكل لقطة ظهرت في sheet-shots.png ونُظر إليها.
