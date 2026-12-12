"""렛츠인슈 디자인시스템 이행 변환 (2026-12-12).

저장소 루트에서 실행하면 14파일을 변환한다.
순서: 진입 HTML 토큰 링크·캐시버스터 → 셸 생성기 → lds-v2 매핑 층 →
insu-v3 리터럴 치환 → mobile-320/lds-controls 캡션 토큰.
각 치환은 횟수를 assert로 검증하고, 마지막에 치환 횟수를 출력한다.
"""
import collections
import pathlib
import re

E = pathlib.Path('.')
counts = collections.Counter()

TOKENS_LINK = '<link rel="stylesheet" href="https://pyw31337.github.io/lets/sdk/lds-tokens.css?v=1.0.0">'
BASE_LINK = '<link rel="stylesheet" href="https://pyw31337.github.io/lets/sdk/lds-base.css?v=1.0.0">'


def exact(path, pairs, label):
    s = path.read_text()
    for old, new, want in pairs:
        got = s.count(old)
        assert got == want, f'{path}: {old!r} count {got} != {want}'
        s = s.replace(old, new)
        counts[label] += got
    path.write_text(s)


HTML_PAGES = ['index.html', 'products.html', 'product.html', 'compare.html',
              'rankings.html', 'cases.html', 'claim.html', 'news.html', 'terms.html']
for name in HTML_PAGES:
    p = E / name
    s = p.read_text()
    old = '<link rel="stylesheet" href="css/lds-v2.css?v=20261208b">'
    assert s.count(old) == 1, name
    s = s.replace(old, TOKENS_LINK + '\n' + BASE_LINK + '\n'
                  '<link rel="stylesheet" href="css/lds-v2.css?v=20261212a">')
    counts['html token links'] += 1
    s, n = re.subn(r'css/insu-v3\.css\?v=2026121[12]a', 'css/insu-v3.css?v=20261212b', s)
    assert n == 1, name
    counts['html insu-v3 cachebuster'] += n
    if name in ('claim.html', 'terms.html'):
        old = '<link rel="stylesheet" href="css/lds-controls.css">'
        assert s.count(old) == 1, name
        s = s.replace(old, '<link rel="stylesheet" href="css/lds-controls.css?v=20261212a">')
        counts['html lds-controls cachebuster'] += 1
    p.write_text(s)

exact(E / 'scripts/insu/build_product_pages.py', [
    ('<link rel="stylesheet" href="../__CSS_LDS__">',
     TOKENS_LINK + '\n' + BASE_LINK + '\n'
     '<link rel="stylesheet" href="../__CSS_LDS__">', 1),
    ('<div class="container" style="padding-block:32px">',
     '<div class="container" style="padding-block:var(--lds-sp-8, 32px)">', 1),
    ('<h1 style="font-size:26px;line-height:1.25;margin:0 0 10px">__H1__</h1>',
     '<h1 style="font-size:var(--lds-fs-h2, 24px);line-height:1.3;'
     'margin:0 0 var(--lds-sp-3, 12px)">__H1__</h1>', 1),
    ('<p style="margin:0 0 6px;color:var(--ink-2)">__SUBLINE__</p>',
     '<p style="margin:0 0 var(--lds-sp-2, 8px);color:var(--ink-2)">__SUBLINE__</p>', 1),
    ('<p style="margin:0 0 18px"><a class="link-quiet" href="../products.html">',
     '<p style="margin:0 0 var(--lds-sp-5, 20px)"><a class="link-quiet" href="../products.html">', 1),
], 'shell generator')

FS = {'12': 'fs-caption, 12', '12.5': 'fs-caption, 12',
      '13': 'fs-sm, 13', '13.5': 'fs-sm, 13',
      '14': 'fs-body, 15', '14.5': 'fs-body, 15', '15': 'fs-body, 15', '15.5': 'fs-body, 15',
      '16': 'fs-lg, 17', '16.5': 'fs-lg, 17', '17': 'fs-lg, 17', '17.5': 'fs-lg, 17',
      '19': 'fs-h3, 20', '20': 'fs-h3, 20', '21': 'fs-h3, 20',
      '22': 'fs-h2, 24', '23': 'fs-h2, 24', '26': 'fs-h2, 24',
      '31': 'fs-h1, 32', '36': 'fs-h1, 32'}
SP = {'4': 'sp-1, 4', '5': 'sp-1, 4',
      '6': 'sp-2, 8', '7': 'sp-2, 8', '8': 'sp-2, 8', '9': 'sp-2, 8',
      '10': 'sp-3, 12', '11': 'sp-3, 12', '12': 'sp-3, 12', '13': 'sp-3, 12',
      '14': 'sp-4, 16', '15': 'sp-4, 16', '16': 'sp-4, 16', '17': 'sp-4, 16',
      '18': 'sp-5, 20', '20': 'sp-5, 20',
      '22': 'sp-6, 24', '24': 'sp-6, 24', '26': 'sp-6, 24', '28': 'sp-6, 24',
      '30': 'sp-8, 32', '32': 'sp-8, 32', '34': 'sp-8, 32', '36': 'sp-8, 32',
      '38': 'sp-10, 40', '40': 'sp-10, 40',
      '44': 'sp-12, 48', '46': 'sp-12, 48', '48': 'sp-12, 48', '56': 'sp-12, 48',
      '60': 'sp-16, 64', '64': 'sp-16, 64', '70': 'sp-16, 64',
      '90': 'sp-16, 64', '100': 'sp-16, 64'}
RADIUS = {'4': 'r-sm, 6', '5': 'r-sm, 6', '6': 'r-sm, 6',
          '7': 'r-md, 10', '8': 'r-md, 10', '9': 'r-md, 10', '10': 'r-md, 10',
          '12': 'r-lg, 16', '14': 'r-lg, 16', '15': 'r-lg, 16', '16': 'r-lg, 16',
          '18': 'r-lg, 16', '999': 'r-full, 999'}
FW = {'550': '500', '640': '600', '650': '600', '680': '600',
      '720': '700', '740': '700',
      '750': '800', '760': '800', '770': '800', '780': '800'}


def tok(spec):
    name, val = spec.split(', ')
    return f'var(--lds-{name}, {val}px)'


def decl_sub(s, props, mapping, label):
    def repl(m):
        if 'clamp(' in m.group(2) or 'var(' in m.group(2):
            return m.group(0)

        def one(mm):
            v = mm.group(1)
            if v in mapping:
                counts[f'{label} {v}'] += 1
                return tok(mapping[v])
            return mm.group(0)
        return m.group(1) + re.sub(r'(?<![0-9.\-])([0-9]+(?:\.[0-9]+)?)px\b', one, m.group(2))
    return re.sub(r'((?:' + props + r')\s*:\s*)([^;}]+)', repl, s)


def literal_rules(s):
    s = decl_sub(s, r'font-size', FS, 'font-size')
    s = decl_sub(s, r'(?:margin|padding)(?:-[a-z]+)?|gap|row-gap|column-gap', SP, 'spacing')
    s = decl_sub(s, r'border-radius', RADIUS, 'radius')

    def fw(m):
        if m.group(2) in FW:
            counts[f"font-weight {m.group(2)}"] += 1
            return m.group(1) + FW[m.group(2)]
        return m.group(0)
    return re.sub(r'(font-weight\s*:\s*)([0-9]+)\b', fw, s)


p = E / 'css/lds-v2.css'
exact(p, [
    ('--surface: #ffffff;', '--surface: var(--lds-surface, #ffffff);', 1),
    ('--canvas: #f7f8fa;', '--canvas: var(--lds-bg, #f8fafc);', 1),
    ('--muted: #f1f3f6;', '--muted: var(--lds-surface-2, #f1f5f9);', 1),
    ('--surface-inverse: #111827;', '--surface-inverse: var(--lds-ink, #0f172a);', 1),
    ('--ink: #111827;', '--ink: var(--lds-ink, #0f172a);', 1),
    ('--ink-2: #4b5563;', '--ink-2: var(--lds-ink-2, #334155);', 1),
    ('--ink-3: #6a6e76;', '--ink-3: var(--lds-muted, #64748b);', 1),
    ('--ink-inverse: #ffffff;', '--ink-inverse: var(--lds-surface, #ffffff);', 1),
    ('--line: #e5e7eb;', '--line: var(--lds-line, #e2e8f0);', 1),
    ('--line-soft: #f3f4f6;', '--line-soft: var(--lds-surface-2, #f1f5f9);', 1),
    ('--line-strong: #d1d5db;', '--line-strong: var(--lds-line-strong, #cbd5e1);', 1),
    ('--positive: #0b7a5c;', '--positive: var(--lds-ok, #117c49);', 1),
    ('--positive-soft: #eaf5f1;', '--positive-soft: var(--lds-ok-soft, #e6f4ec);', 1),
    ('--caution: #9a5b06;', '--caution: var(--lds-warn, #b7791f);', 1),
    ('--caution-soft: #fbf3e6;', '--caution-soft: var(--lds-warn-soft, #faf0dc);', 1),
    ('--negative: #b42318;', '--negative: var(--lds-danger, #d33a3a);', 1),
    ('--negative-soft: #fdeeec;', '--negative-soft: var(--lds-danger-soft, #fbeaea);', 1),
    ('--font-sans: "Pretendard Variable", Pretendard, -apple-system, BlinkMacSystemFont,\n'
     '    "Noto Sans CJK KR", "Malgun Gothic", system-ui, sans-serif;',
     '--font-sans: var(--lds-font-sans, "Pretendard Variable", Pretendard, sans-serif);', 1),
    ('--font-serif: "Noto Serif CJK KR", "Nanum Myeongjo", Georgia, serif;',
     '--font-serif: var(--lds-font-serif, "Noto Serif KR", serif);', 1),
    ('--font-mono: ui-monospace, SFMono-Regular, "SF Mono", Menlo, monospace;',
     '--font-mono: var(--lds-font-mono, ui-monospace, monospace);', 1),
    ('--fs-display: 52px;', '--fs-display: var(--lds-fs-display, clamp(32px, 5vw, 48px));', 1),
    ('--fs-h1: 32px;', '--fs-h1: var(--lds-fs-h1, 32px);', 1),
    ('--fs-h2: 22px;', '--fs-h2: var(--lds-fs-h2, 24px);', 1),
    ('--fs-h3: 17px;', '--fs-h3: var(--lds-fs-h3, 20px);', 1),
    ('--fs-body: 15px;', '--fs-body: var(--lds-fs-body, 15px);', 1),
    ('--fs-sm: 13.5px;', '--fs-sm: var(--lds-fs-sm, 13px);', 1),
    ('--fs-caption: 12.5px;', '--fs-caption: var(--lds-fs-caption, 12px);', 1),
    ('--fs-micro: 11.5px;', '--fs-micro: var(--lds-fs-caption, 12px);', 1),
    ('--lh-display: 1.08;', '--lh-display: var(--lds-lh-tight, 1.3);', 1),
    ('--lh-h1: 1.22;', '--lh-h1: var(--lds-lh-tight, 1.3);', 1),
    ('--lh-h2: 1.34;', '--lh-h2: var(--lds-lh-tight, 1.3);', 1),
    ('--lh-body: 1.62;', '--lh-body: var(--lds-lh-body, 1.6);', 1),
    ('--s-1: 4px;', '--s-1: var(--lds-sp-1, 4px);', 1),
    ('--s-2: 8px;', '--s-2: var(--lds-sp-2, 8px);', 1),
    ('--s-3: 12px;', '--s-3: var(--lds-sp-3, 12px);', 1),
    ('--s-4: 16px;', '--s-4: var(--lds-sp-4, 16px);', 1),
    ('--s-5: 20px;', '--s-5: var(--lds-sp-5, 20px);', 1),
    ('--s-6: 24px;', '--s-6: var(--lds-sp-6, 24px);', 1),
    ('--s-7: 32px;', '--s-7: var(--lds-sp-8, 32px);', 1),
    ('--s-8: 40px;', '--s-8: var(--lds-sp-10, 40px);', 1),
    ('--s-9: 48px;', '--s-9: var(--lds-sp-12, 48px);', 1),
    ('--s-10: 64px;', '--s-10: var(--lds-sp-16, 64px);', 1),
    ('--s-12: 96px;', '--s-12: var(--lds-sec-gap, clamp(40px, 6vw, 72px));', 1),
    ('--r-4: 4px;', '--r-4: var(--lds-r-sm, 6px);', 1),
    ('--r-8: 8px;', '--r-8: var(--lds-r-md, 10px);', 1),
    ('--r-12: 12px;', '--r-12: var(--lds-r-lg, 16px);', 1),
    ('--r-16: 16px;', '--r-16: var(--lds-r-lg, 16px);', 1),
    ('--r-20: 20px;', '--r-20: var(--lds-r-xl, 24px);', 1),
    ('--r-pill: 999px;', '--r-pill: var(--lds-r-full, 999px);', 1),
    ('--shadow-1: 0 1px 2px rgba(17, 24, 39, 0.04);',
     '--shadow-1: var(--lds-shadow-sm, 0 1px 2px rgba(15, 23, 42, .06));', 1),
    ('--shadow-2: 0 2px 8px rgba(17, 24, 39, 0.05), 0 1px 2px rgba(17, 24, 39, 0.04);',
     '--shadow-2: var(--lds-shadow-md, 0 4px 16px rgba(15, 23, 42, .08));', 1),
    ('--container: 1200px;', '--container: var(--lds-page-max, 1320px);', 1),
    ('--gutter: 24px;', '--gutter: var(--lds-gutter, clamp(16px, 4vw, 32px));', 1),
], 'lds-v2 mapping')
s = literal_rules(p.read_text())
s, n = re.subn(r'(?m)^(\s*height\s*:\s*)44px\b', r'\g<1>var(--lds-hit, 44px)', s)
assert n == 1, f'lds-v2 height 44: {n}'
counts['lds-v2 hit'] += n
p.write_text(s)

p = E / 'css/insu-v3.css'
exact(p, [
    ('--v3-max: 1440px;', '--v3-max: var(--lds-page-max, 1320px);', 1),
    ('font-size: clamp(38px, 5vw, 58px);',
     'font-size: var(--lds-fs-display, clamp(32px, 5vw, 48px));', 1),
    ('font-size: clamp(26px, 3vw, 34px);', 'font-size: clamp(24px, 3vw, 32px);', 1),
    ('font-size: clamp(30px, 4vw, 46px);', 'font-size: clamp(32px, 4vw, 48px);', 1),
    ('font-size: clamp(24px, 3.2vw, 34px);', 'font-size: clamp(24px, 3.2vw, 32px);', 1),
    ('font-size: clamp(28px, 3.4vw, 40px);', 'font-size: clamp(24px, 3.4vw, 32px);', 1),
    ('.hero-search input { flex: 1; min-width: 0; height: 100%; border: 0; outline: 0; '
     'background: transparent; font-size: 15.5px; }',
     '.hero-search input { flex: 1; min-width: 0; height: 100%; border: 0; outline: 0; '
     'background: transparent; font-size: var(--lds-input-fs, 16px); }', 1),
    ('.toolbar__search input { flex: 1; min-width: 0; border: 0; outline: 0; '
     'background: transparent; font-size: 13.5px; }',
     '.toolbar__search input { flex: 1; min-width: 0; border: 0; outline: 0; '
     'background: transparent; font-size: var(--lds-input-fs, 16px); }', 1),
    ('.hero-search input { font-size: 14.5px; }',
     '.hero-search input { font-size: var(--lds-input-fs, 16px); }', 1),
    ('border-radius: 10px; background: var(--surface); font-family: inherit; font-size: 13.5px;',
     'border-radius: 10px; background: var(--surface); font-family: inherit; '
     'font-size: var(--lds-input-fs, 16px);', 1),
    ('.section-v3 { padding-block: 84px; }',
     '.section-v3 { padding-block: var(--lds-sec-gap, clamp(var(--lds-sp-10, 40px), 6vw, 72px)); }', 1),
    ('gap: clamp(24px, 4vw, 56px);',
     'gap: clamp(var(--lds-sp-6, 24px), 4vw, var(--lds-sp-12, 48px));', 1),
    ('background: var(--surface, #fff);', 'background: var(--surface);', 1),
], 'insu-v3 special')
s = literal_rules(p.read_text())
s, n = re.subn(r'(min-height\s*:\s*)44px\b', r'\g<1>var(--lds-hit, 44px)', s)
assert n == 5, f'insu-v3 min-height 44: {n}'
counts['insu-v3 hit'] += n
p.write_text(s)

p = E / 'css/mobile-320-p1p2.css'
s, n = re.subn(r'(font-size\s*:\s*)12px\b', r'\g<1>var(--lds-fs-caption, 12px)', p.read_text())
assert n == 2, f'mobile-320 caption: {n}'
counts['mobile-320 caption'] += n
p.write_text(s)

p = E / 'css/lds-controls.css'
s, n = re.subn(r'(font-size\s*:\s*)10(?:\.5)?px\b', r'\g<1>var(--lds-fs-caption, 12px)', p.read_text())
assert n == 3, f'lds-controls caption: {n}'
counts['lds-controls caption'] += n
p.write_text(s)

for k in sorted(counts):
    print(k, counts[k])
print('total', sum(counts.values()))
