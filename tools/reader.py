"""Build the offline Obsidian ZIP from committed files.

Run python tools/reader.py OUTPUT.zip from the book root.
The GitHub edition uses heading slugs. Obsidian resolves the actual heading text.
"""
from io import BytesIO
from pathlib import Path
from urllib.parse import quote
from zipfile import ZipFile
import posixpath
import re
import subprocess
import sys


def slug(title):
    return re.sub(r'[^\w -]', '', title.strip().lower()).replace(' ', '-')


def reader_files(files):
    """Keep the text, rendered illustrations, vault defaults and license."""
    result = {p: data for p, data in files.items()
              if p.endswith('.md') or p == 'LICENSE' or p.startswith('.obsidian/')
              or (p.startswith('figures/') and p.endswith(('.svg', '.png')))}
    titles = {}
    for path, data in result.items():
        if not path.endswith('.md'):
            continue
        for heading in re.findall(r'^#{1,6} (.+)$', data.decode('utf8'), re.M):
            title = heading.strip()
            titles.setdefault((path, slug(title)), []).append(title)

    def obsidian_link(match):
        relative, fragment = match.groups()
        target = posixpath.normpath(posixpath.join(posixpath.dirname(path), relative))
        headings = titles.get((target, fragment), [])
        if len(headings) != 1:
            raise ValueError(f'{path} ambiguous or missing heading {target}#{fragment}')
        return f']({relative}#{quote(headings[0])})'

    for path, data in result.items():
        if path.endswith('.md'):
            text = re.sub(r'\]\(([^():\s#]+\.md)#([\w-]+)\)', obsidian_link, data.decode('utf8'))
            result[path] = text.encode('utf8')
    return result


def build(destination):
    archive = subprocess.check_output(['git', 'archive', '--format=zip', 'HEAD'])
    with ZipFile(BytesIO(archive)) as source:
        files = reader_files({f: source.read(f) for f in source.namelist() if not f.endswith('/')})
        with ZipFile(destination, 'x') as book:
            for path, data in files.items():
                entry = source.getinfo(path)
                entry.filename = 'Silicon-Design-Notebook-Full/' + path
                book.writestr(entry, data)


if __name__ == '__main__':
    if len(sys.argv) != 2 or not Path('reference/Contents.md').exists():
        sys.exit('Run python tools/reader.py OUTPUT.zip from the full notebook root.')
    build(Path(sys.argv[1]))
