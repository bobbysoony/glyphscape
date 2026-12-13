"""Build a single offline Watcher preview. No third-party Python packages needed."""
import argparse
import base64
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
ORDER = ['glgrid', 'world', 'sprites', 'mantle', 'wayside', 'endviews', 'traffic', 'actors', 'scene']


def bundle():
    # These modules only use named and namespace imports. Close each
    # in its own scope, so opening the preview from file:// needs no fetch.
    modules = ["const modules = {renderer:{FONT_FAMILY:'JetBrains Mono', loadFont: async()=>document.fonts.ready}};"]
    def dependency(match):
        names, source = match.groups()
        if names.startswith('* as '):
            names = names[5:]
        return f'const {names} = modules.{Path(source).stem};'
    for name in ORDER:
        folder = ROOT / 'core' if name == 'glgrid' else ROOT / 'core/watcher'
        js = (folder / (name+'.js')).read_text(encoding='utf-8')
        js = re.sub(r"^import (.+?) from '(.+?)';", dependency, js, flags=re.M)
        exports = re.findall(r'^export (?:async )?(?:function|const) (\w+)', js, re.M)
        js = re.sub(r'^export ', '', js, flags=re.M)
        modules.append('modules.'+name+'=(()=>{\n'+js+'\nreturn {'+', '.join(exports)+'};})();')
    return '\n'.join(modules)


def build(quality='ultra'):
    template = (HERE/'standalone.html').read_text(encoding='utf-8')
    files = ['base.json', 'base-medium.json', 'base-high.json', 'base-300k.json', 'base-400k.json', 'sprites.json']
    assets = {'art/watcher/'+f:json.loads((ROOT/'art/watcher'/f).read_text(encoding='utf-8')) for f in files}
    font = base64.b64encode((ROOT/'fonts/JetBrainsMono-Regular.woff2').read_bytes()).decode()
    filename = 'The-Watcher.html' if quality == 'ultra' else f'Watcher-{quality.upper()}.html'
    out = ROOT / 'dist' / filename
    out.parent.mkdir(exist_ok=True)
    html = template.replace('/* MODULES */', bundle()).replace('FONT_DATA', font)
    html = html.replace('INITIAL_DETAIL', quality)
    html = html.replace('FONT_LICENSE', (ROOT/'fonts/OFL.txt').read_text(encoding='utf-8'))
    html = html.replace('/* ART */', json.dumps(assets, separators=(',',':')).replace('<', r'\u003c'))
    out.write_text(html, encoding='utf-8')
    print(out)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--quality', choices=['medium','high','ultra','300k','400k'], default='ultra')
    build(parser.parse_args().quality)
