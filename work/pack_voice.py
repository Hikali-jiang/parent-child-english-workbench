"""Verify complete speech coverage and export an optional self-contained HTML."""
import base64, json, re, sys
from pathlib import Path
import build_page as b
import us_voice as voice

def export(target):
    html=b.OUT.read_text(encoding='utf-8')
    match=re.search(r'^var US_AUDIO=(.*);$',html,re.M)
    urls=json.loads(match[1])
    lines={r[4] for r in b.load_corpus()[2]} | {r[2] for r in b.load_fallback()[1]}
    assert set(urls)==lines and 'speechSynthesis' not in html
    for line,path in urls.items():
        assert path=='audio/'+voice.filename(line)
        data=(b.OUT.parent/path).read_bytes()
        assert len(data)>600
        urls[line]='data:audio/mpeg;base64,'+base64.b64encode(data).decode()
    packed=json.dumps(urls,ensure_ascii=False,separators=(',',':'))
    target.write_text(html[:match.start(1)]+packed+html[match.end(1):],encoding='utf-8')
    print(len(lines),'lines',target.stat().st_size,'bytes')

if __name__=='__main__': export(Path(sys.argv[1]))
