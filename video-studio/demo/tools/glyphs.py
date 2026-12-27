"""Shape Arabic with HarfBuzz, then export the joined glyph outlines as SVG paths (dots separated from bodies).
usage: glyphs.py font.woff2 WEIGHT out.json "خـط" "بخـط" """
import sys, json, uharfbuzz as hb, tempfile, os
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.boundsPen import BoundsPen
src, wght, out, *words = sys.argv[1:]
f = instantiateVariableFont(TTFont(src), {'wght': float(wght)}); f.flavor = None
t = tempfile.NamedTemporaryFile(suffix='.ttf', delete=False).name; f.save(t)
font = hb.Font(hb.Face(hb.Blob.from_file_path(t))); os.unlink(t); gs = f.getGlyphSet()
def contours(name):
    p = DecomposingRecordingPen(gs); gs[name].draw(p); cur, res = [], []
    for op in p.value:
        cur.append(op)
        if op[0] in ('closePath', 'endPath'): res.append(cur); cur = []
    return res
def emit(cs):
    s, b = SVGPathPen(gs, ntos=lambda v: f'{v:.1f}'.rstrip('0').rstrip('.')), BoundsPen(gs)
    for c in cs:
        for n, a in c: getattr(s, n)(*a); getattr(b, n)(*a)
    return {'d': s.getCommands(), 'box': [round(v, 1) for v in b.bounds]} if cs else None
def box(c):
    b = BoundsPen(gs); [getattr(b, n)(*a) for n, a in c]; return b.bounds
res = {'upm': f['head'].unitsPerEm, 'words': {}}
for w in words:
    b = hb.Buffer(); b.add_str(w); b.guess_segment_properties(); hb.shape(font, b); g = []
    for i, p in zip(b.glyph_infos, b.glyph_positions):        # visual order, left to right
        n = f.getGlyphName(i.codepoint); cs = contours(n)
        joined = [c for c in cs if box(c)[1] < 80 and box(c)[3] > 80] ; top = [c for c in cs if c not in joined]
        inner = [c for c in top if any(box(j)[0] < box(c)[0] and box(j)[2] > box(c)[2] and box(j)[1] < box(c)[1] and box(j)[3] > box(c)[3] for j in joined)]
        dots = [c for c in top if c not in inner and box(c)[2]-box(c)[0] < 230 and box(c)[3]-box(c)[1] < 230]
        g.append({'glyph': n, 'char': w[i.cluster], 'advance': p.x_advance, 'body': emit([c for c in cs if c not in dots]), 'dots': emit(dots)})
    res['words'][w] = g
json.dump(res, open(out, 'w'), ensure_ascii=False, indent=1)
for w, g in res['words'].items(): print(w, [(x['glyph'], x['char'], x['advance'], x['body']['box'], x['dots'] and x['dots']['box']) for x in g])
