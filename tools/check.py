"""Portable publication checks. Run with Python 3.10+ from the repository root."""
from collections import Counter
from pathlib import Path
from urllib.parse import unquote
from xml.etree import ElementTree as ET
import json
import posixpath
import re
import sys

files = {p.as_posix() for p in Path('.').rglob('*') if p.is_file()
         and not set(p.parts) & {'.git', '.obsidian', 'node_modules', '.tikz-cache'}}
notes = sorted(f for f in files if f.endswith('.md'))
errors = []
counts = Counter()
images = set()
headings = {}

def heading_id(heading):
    plain = re.sub(r'\[([^]]*)\]\([^)]+\)', r'\1', heading).strip().lower()
    return re.sub(r'[^\w -]', '', plain).replace(' ', '-')

for f in notes:
    text = Path(f).read_text(encoding='utf-8')
    headings[f] = {heading_id(h) for h in re.findall(r'^#{1,6} (.+)', text, re.M)}

for f in notes:
    src = Path(f).read_text(encoding='utf-8')
    if re.search(r'^\x60{3}(tikz|wavedrom)\b', src, re.M):
        errors.append(f'{f} still needs a plugin')
    counts['Mermaid'] += len(re.findall(r'^\x60{3}mermaid\b', src, re.M))
    if '/' in f and f.split('/')[0][:2].isnumeric() and not f.endswith('00_Index.md'):
        counts['chapters'] += 1
    if f.startswith('interview_prep/') and not f.endswith('00_Index.md'):
        counts['banks'] += 1
    if '/' in f and (f[:2].isnumeric() or f.startswith('interview_prep/')) and not f.endswith('00_Index.md'):
        if len(re.findall(r'^## Design check$', src, re.M)) != 1:
            errors.append(f'{f} expected one design check')
        if not re.search(r'^\*\*.+\?\*\*$', src[:1800], re.M):
            errors.append(f'{f} missing opening question')
    display_math = False
    fence = False
    for i, line in enumerate(src.splitlines(),1):
        if re.match(r'^\s{0,3}\x60{3}',line):
            fence = not fence
            continue
        if fence:
            continue
        if line.count("$$") % 2:
            display_math = not display_math
            continue
        if display_math:
            continue
        for marker, alt, href in re.findall(r'(!?)\[([^\]\n]*)\]\(([^)\s]+)\)',re.sub(r'\x60[^\x60]*\x60','',line)):
            target = unquote(href.split('#')[0])
            if not target and href.startswith('#'):
                fragment = unquote(href[1:])
                counts['section links'] += 1
                if fragment not in headings[f]:
                    errors.append(f'{f}:{i} cannot find heading {href}')
                continue
            if not target or re.match(r'^\w+:',target):
                continue
            path = posixpath.normpath(posixpath.join(posixpath.dirname(f),target))
            if path not in files:
                errors.append(f'{f}:{i} cannot find {path}')
            fragment = unquote(href.partition('#')[2])
            if fragment and path in headings:
                counts['section links'] += 1
                if fragment not in headings[path]:
                    errors.append(f'{f}:{i} cannot find heading {href}')
            if marker:
                images.add(path)
                if not alt.strip():
                    errors.append(f'{f}:{i} missing alternative')
            counts['local links'] += 1
    if fence:
        errors.append(f'{f} unmatched code fence')
    if display_math:
        errors.append(f'{f} unmatched display math delimiter')
for f in sorted(files):
    if not f.startswith('figures/'):
        continue
    path = Path(f)
    if path.suffix in ('.png', '.svg'):
        counts['static figures'] += 1
        if f not in images:
            errors.append(f'unused image {f}')
        if path.suffix == '.png':
            if path.read_bytes()[:8] != b'\x89PNG\r\n\x1a\n':
                errors.append(f'bad PNG {f}')
        else:
            svg = ET.parse(f).getroot()
            if 'viewBox' not in svg.attrib:
                errors.append(f'missing viewBox {f}')
    elif path.suffix in ('.tex','.json'):
        if path.suffix == '.tex':
            counts['circuits'] += 1
            if r'\usepackage{circuitikz}' not in path.read_text(encoding='utf-8'):
                errors.append(f'no CircuitikZ {f}')
            ext = '.png'
        else:
            counts['WaveDrom'] += 1
            json.loads(path.read_text(encoding='utf-8'))
            ext = '.svg'
        if path.with_suffix(ext).as_posix() not in files:
            errors.append(f'missing render for {f}')
if json.loads(Path('.obsidian/community-plugins.json').read_text(encoding='utf-8')) != []:
    errors.append('Unexpected community-plugin requirement')
if not counts['chapters'] or not counts['circuits']:
    errors.append('Run this script from the repository root')
print(len(notes),'pages',dict(counts))
for error in errors:
    print(error)
sys.exit(bool(errors))
