"""Rebuild the local illustrated post and its ZIP from the release Markdown and PNGs.

    python build_article.py --release <directory containing the release ZIPs and 아카라이브_게시자료>

Needs: pip install markdown Pillow
"""
import argparse
from base64 import b64encode, b64decode
from hashlib import sha256
from html import escape, unescape
from pathlib import Path
from urllib.parse import unquote
from zipfile import ZipFile, ZIP_DEFLATED
import json
import re
import markdown
from PIL import Image

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--release", type=Path, required=True)
release = parser.parse_args().release.resolve(strict=True)
bundle = release / "아카라이브_게시자료"
md = bundle / "아카라이브_배포글.md"
preview = bundle / "아카라이브_배포글.html"
plain = bundle / "게시용_본문.txt"
text = md.read_text(encoding="utf8")
fragment = markdown.markdown(text, extensions=["fenced_code", "attr_list", "toc"]).rstrip()+"\n"
title, text_body = text.strip().split("\n",1)
title = title.removeprefix("# ")
assert "**" not in fragment and fragment.count("<h1 ")==1
assert "Collections → 261118" not in text and "M:\\" not in text

pics = []
def insert_figure(match):
    rel = Path(unquote(unescape(match[2])))
    src = bundle / rel
    assert src.parent == bundle/"이미지" and src.exists()
    blob = src.read_bytes()
    with Image.open(src) as im:
        w,h = im.size
        im.verify()
    pics.append((rel.as_posix(),w,h,sha256(blob).hexdigest()))
    return (f'<figure data-filename="{escape(src.name)}"><img width="{w}" height="{h}" '
            f'alt="{match[1]}" src="data:image/png;base64,{b64encode(blob).decode()}" /></figure>')
fragment = re.sub(r'<p><img alt="([^"]*)" src="([^"]+)" /></p>',insert_figure,fragment)
assert pics and len(pics)==len(set(p[0] for p in pics))
assert [p[0] for p in pics] == [f.relative_to(bundle).as_posix() for f in sorted((bundle/"이미지").glob("*.png"))]

def marker(filename):
    return "[그림 삽입 · "+filename+"]"

in_code=False
blocks=[]
for line in text_body.splitlines():
    if line.startswith(chr(96)*3):
        in_code = not in_code
        continue
    if not in_code:
        line=re.sub(r'^#{1,6} ', '',line)
        line=re.sub(r'\s*\{#skin-normal\}$','',line)
        line=re.sub(r'!\[[^]]*\]\(([^)]+)\)',lambda m:marker(Path(m[1]).name),line)
        line=re.sub(r'\[([^]]+)\]\(#skin-normal\)',r'\1',line)
        line=re.sub(r'\[([^]]+)\]\((https?://[^)]+)\)',lambda m:m[1]+" ("+m[2]+")",line)
        line=line.replace(chr(96),"").replace("**","")
        line=re.sub(r'(?<!\w)\*([^*\n]+)\*',r'\1',line)
    blocks.append(line)
assert not in_code
copyable="\n".join(blocks).strip()
plain.write_text(copyable+"\n",encoding="utf-8-sig")
encoded=json.dumps(copyable,ensure_ascii=False).replace("<","\\u003c")
css="""
:root{color-scheme:light;--green:#115b47;--ink:#182e29;--muted:#51615c;--line:#d7ded8}
*{box-sizing:border-box} body{margin:0;background:#f7f7f3;color:var(--ink);font-family:"Malgun Gothic","맑은 고딕",system-ui,sans-serif;font-size:17px;line-height:1.8;word-break:keep-all;overflow-wrap:anywhere}
.tools,main{max-width:850px;margin:auto} .tools{padding:16px 26px;display:flex;align-items:center;gap:8px;flex-wrap:wrap;color:var(--muted);font-size:.81rem}
.tools small{font-size:inherit}.tools button{font:inherit;cursor:pointer;background:#fff;color:var(--green);border:1px solid #9db8ac;padding:7px 13px;border-radius:5px}.tools button:focus-visible,a:focus-visible{outline:3px solid #c66b1a;outline-offset:3px}
.tools #body-copy{color:white;background:var(--green);border-color:var(--green);font-weight:700}
main{background:#fff;padding:36px clamp(19px,5vw,65px) 57px;border-top:4px solid var(--green)} h1,h2,h3{line-height:1.4;text-wrap:balance;letter-spacing:-.035em}
h1{font-size:clamp(27px,4.4vw,38px)}h2{font-size:clamp(24px,3.4vw,28px)}h3{font-size:clamp(20px,3vw,23px)}
article>*{margin:0}article>*+*{margin-top:16px}article>h2{margin-top:40px}article>h3{margin-top:28px}article>figure,article>figure+*{margin-top:28px}article>figure+h2{margin-top:40px}article>h2+h3{margin-top:14px}
article p,article li{text-wrap:pretty}ul,ol{padding-left:1.5em}li+li{margin-top:10px}li>p{margin:0}li>p+p{margin-top:8px}strong{font-weight:700}
a{color:var(--green);text-underline-offset:.18em} code,pre{font-family:Consolas,"Malgun Gothic",monospace}
code{font-size:.91em;background:#eef2ee;border-radius:.25em;padding:.08em .22em}pre{background:#182e29;color:#f6f9f5;padding:16px;border-radius:6px;line-height:1.55;white-space:pre-wrap;word-break:normal;overflow-wrap:anywhere}pre code{background:none;padding:0}
figure{text-align:center}figure img{display:block;margin:auto;max-width:100%;height:auto}
@media(max-width:600px){body{font-size:16px}.tools{padding:10px 14px}.tools small{flex-basis:100%}main{padding:22px 16px 38px}}
@media screen and (prefers-color-scheme:dark){
  :root{color-scheme:dark;--green:#8bdfbe;--ink:#e6efeb;--muted:#b3c1bb}
  body{background:#151a18}main,.tools button{background:#202623}.tools #body-copy{color:#14251d}
  code{background:#303a34}pre{background:#121815;color:var(--ink)}pre code{background:none}
}
@media print{body{background:white}.tools{display:none}main{border:0;padding:0}figure,pre{break-inside:avoid}}
"""
js=r"""
const plain=BODYTEXT;
const record=document.querySelector('article'), statusLine=document.getElementById('hint');
const heading=record.querySelector('h1').textContent;

// Keep short keyboard chords together and allow long paths to wrap at delimiters.
for(const el of record.querySelectorAll('strong,code')){
  if(el.closest('pre'))continue;
  const text=el.textContent;
  if(text.length<=24 && (/(?:Ctrl|Alt|Shift|Space) \+ /.test(text) || /^[A-Z][a-z]+ [A-Z][a-z]+$/.test(text))){
    el.style.whiteSpace='nowrap';
  }else if(el.tagName==='CODE' && text.length>22 && /^[\w./\\-]+$/.test(text)){
    const parts=text.split(/(?<=[_./\\-])/);
    el.replaceChildren();
    for(const [i,part] of parts.entries()){
      if(i)el.append(document.createElement('wbr'));
      el.append(part);
    }
  }
}

function readingGap(previous,current){
  if(current==='H2')return 40;
  if(current==='H3')return previous==='H2'?14:28;
  if(previous==='FIGURE' || current==='FIGURE')return 28;
  if(previous==='H2' || previous==='H3')return 14;
  return 16;
}

function postHtml(withImages){
  const post=record.cloneNode(true);
  post.querySelector('h1').remove();
  // A local fragment can turn into a file:// link when pasted into another site.
  for(const a of post.querySelectorAll('a[href^="#"]'))a.replaceWith(...a.childNodes);
  let previous='';
  for(let block of Array.from(post.children)){
    const kind=block.tagName;
    if(previous){
      // An actual blank line survives rich editors that discard margins and classes.
      const space=document.createElement('div');
      space.setAttribute('aria-hidden','true');
      space.style.cssText='margin:0;padding:0;font-size:1px;line-height:'+readingGap(previous,kind)+'px';
      space.append(document.createElement('br'));
      block.before(space);
    }
    previous=kind;
    if(kind==='FIGURE'){
      const paragraph=document.createElement('p');
      if(withImages){
        const img=block.querySelector('img');
        img.style.cssText='display:block;margin:0 auto;max-width:100%;height:auto';
        paragraph.append(img);
      }else{
        paragraph.textContent='[그림 삽입 · '+block.dataset.filename+']';
      }
      block.replaceWith(paragraph);
      block=paragraph;
    }
    block.style.cssText='margin:0;line-height:1.8;word-break:keep-all;overflow-wrap:anywhere;text-wrap:pretty';
    if(kind==='H2' || kind==='H3'){
      block.style.lineHeight='1.4';
      block.style.textWrap='balance';
      block.style.fontSize=kind==='H2'?'1.45em':'1.18em';
      // Keep section titles bold in editors that normalize heading typography.
      const strong=document.createElement('strong');
      strong.append(...block.childNodes);
      block.append(strong);
    }else if(kind==='OL' || kind==='UL'){
      block.style.paddingLeft='1.5em';
      for(const li of block.querySelectorAll('li+li'))li.style.paddingTop='0.55em';
      for(const p of block.querySelectorAll('li>p'))p.style.margin='0';
    }else if(kind==='PRE'){
      block.style.cssText+=';white-space:pre-wrap;word-break:normal;text-wrap:wrap;line-height:1.55;padding:.7em .85em;border-left:3px solid currentColor;background:rgba(128,128,128,.12)';
      const code=block.querySelector('code');
      if(code)code.style.cssText='font-family:Consolas,monospace;font-size:.93em;color:inherit;background:transparent;white-space:pre-wrap';
    }
  }
  return post.innerHTML;
}

function copyWithEvent(content, html){
  let supplied=false;
  function provide(event){
    if(!event.clipboardData)return;
    event.clipboardData.setData('text/plain',content);
    if(html)event.clipboardData.setData('text/html',html);
    event.preventDefault();
    supplied=true;
  }
  document.addEventListener('copy',provide);
  try{
    return document.execCommand('copy') && supplied;
  }catch{
    return false;
  }finally{
    document.removeEventListener('copy',provide);
  }
}

async function copyForPost(mode){
  const withImages=mode==='images', isTitle=mode==='title';
  const content=isTitle?heading:plain, html=isTitle?'':postHtml(withImages);
  let copied=false;
  try{
    if(html){
      const item=new ClipboardItem({
        'text/html':new Blob([html],{type:'text/html'}),
        'text/plain':new Blob([content],{type:'text/plain'})
      });
      await navigator.clipboard.write([item]);
    }else{
      await navigator.clipboard.writeText(content);
    }
    copied=true;
  }catch{
    copied=copyWithEvent(content,html);
    if(!copied && mode==='markers'){
      try{await navigator.clipboard.writeText(content);copied=true}catch{}
    }
  }
  if(!copied){
    statusLine.textContent=withImages?'그림 포함 복사에 실패했습니다. 그림 자리표시로 복사하거나 게시용_본문.txt를 이용하세요.'
                                   :'복사에 실패했습니다. 제목을 선택하거나 게시용_본문.txt를 이용하세요.';
    return;
  }
  statusLine.textContent=withImages?'본문과 그림 '+record.querySelectorAll('figure').length+'장을 복사했습니다. 편집기에 붙여넣고 그림이 보이는지 확인하세요.'
                      :isTitle?'제목을 복사했습니다.':'그림 자리표시가 있는 본문을 복사했습니다. 같은 번호의 PNG를 넣으세요.';
}
document.getElementById('title-copy').addEventListener('click',()=>copyForPost('title'));
document.getElementById('body-copy').addEventListener('click',()=>copyForPost('images'));
document.getElementById('marker-copy').addEventListener('click',()=>copyForPost('markers'));
""".replace("BODYTEXT",encoded)
html=f'''<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{escape(title)}</title><style>{css}</style></head>
<body><div class="tools" aria-label="게시용 복사"><button id="title-copy" type="button">제목 복사</button><button id="body-copy" type="button">본문 + 그림 {len(pics)}장 복사</button><button id="marker-copy" type="button">그림 자리표시로 복사</button><small id="hint" role="status">글쓰기 본문에 일반 붙여넣기(Ctrl+V)를 사용하세요.</small></div>
<main><article>{fragment}</article></main><script>{js}</script></body></html>'''
preview.write_text(html,encoding="utf8")

release_date=re.search(r'OilSkin_Mask_Toolkit_[\w.-]+_(\d{4}-\d{2}-\d{2})\.zip',text)[1]
zip_path=release/f"아카라이브_게시용_본문과_그림_{release_date}.zip"
members=[preview,md,plain,*sorted((bundle/"이미지").glob("*.png"))]
with ZipFile(zip_path,"w",ZIP_DEFLATED,compresslevel=9) as z:
    for file in members:z.write(file,file.relative_to(bundle).as_posix())
with ZipFile(zip_path) as z:
    assert z.testzip() is None and len(z.namelist())==len(members)
    for file in members:assert z.read(file.relative_to(bundle).as_posix())==file.read_bytes()
for img, info in zip(re.findall(r'src="data:image/png;base64,([^"]+)"',html),pics,strict=True):
    assert sha256(b64decode(img,validate=True)).hexdigest()==info[3]
for item in pics:assert copyable.count(marker(Path(item[0]).name))==1
for name in re.findall(r'[\w.]+\d{4}-\d{2}-\d{2}\.zip',text):
    assert (release/name).is_file(), name
assert fragment.count('id="skin-normal"')==1 and fragment.count('href="#skin-normal"')==1
assert '{#skin-normal}' not in copyable and '](#skin-normal)' not in copyable
print(f"Standalone HTML: {preview.stat().st_size:,} bytes. ZIP: {zip_path.stat().st_size:,}. All {len(pics)} images verified.")
