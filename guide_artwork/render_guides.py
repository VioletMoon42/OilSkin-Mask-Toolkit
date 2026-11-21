"""Render the three-language illustrated OilSkin field guide with Pillow, off screen.

Run: python -B render_guides.py --fx-docs <KatMatcapFX_v12/Docs> [--output <folder>]. No windows are created. Each manual shows
the app in its own language: Korean, English or Simplified Chinese.
The FX page uses a captured frame drawn by the installed XXMI runtime in Korean or English. Source artwork is kept outside
the public package. The hand and cuff come from an original practice atlas.
"""
import argparse
import json
import math
import re
import sys
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

HERE = Path(__file__).resolve().parent
FX_DOCS = None                   # the shared FX's Docs folder (KatMatcapFX_v12/Docs); pass --fx-docs
TARGET = HERE / "output"         # rendered pages; copy them into Docs/Guide when they look right
CAPTURES = HERE / "captures32"   # made by capture_ui.py from the 3.2 windows, one folder per language
ASSETS = HERE / "assets"
sys.dont_write_bytecode = True


W, M = 1100, 56
PAPER, BLACK, SUB = "#F8F7F2", "#152A28", "#405550"
TEAL, SOFT, RULE, ORANGE = "#006858", "#E2F0E8", "#B6C8BD", "#B94B29"
MONO, GREEN, PALE = "#152C2B", "#93E4BE", "#E3EEE6"
FONTDIR = Path("C:/Windows/Fonts")
LOCALES = ("KO", "EN", "ZH-CN")
LANCZOS = Image.Resampling.LANCZOS


@lru_cache(maxsize=None)
def font(lang, size, weight="regular"):
    fonts = {"KO": ["malgun.ttf", "malgunbd.ttf"], "ZH-CN": ["msyh.ttc", "msyhbd.ttc"],
             "EN": ["segoeui.ttf", "segoeuib.ttf"]}
    name = "consola.ttf" if weight == "mono" else fonts[lang][weight == "bold"]
    return ImageFont.truetype(str(FONTDIR / name), size)


@lru_cache(maxsize=None)
def missing_glyph(lang, weight, char):
    face=font(lang,28,weight)
    missing=face.getmask(chr(0x10ffff))
    glyph=face.getmask(char)
    return glyph.size==missing.size and bytes(glyph)==bytes(missing)


def T(ko, en, zh):
    return ko, en, zh


class Page:
    def __init__(self, lang, number, title, lead):
        self.lang = lang
        self.number = number
        self.canvas = Image.new("RGB", (W, 4500), PAPER)
        self.d = ImageDraw.Draw(self.canvas)
        self.y = 42
        self.text("OilSkin", M, self.y, 35, "bold", TEAL)
        self.text(T("이미지 가이드", "Illustrated guide", "图解指南"), M+148, self.y+8, 27)
        self.text(f"{number:02d} / 12", W-M, self.y+10, 26, "mono", TEAL, anchor="rt")
        self.y += 71
        self.rule()
        self.y += 25
        self.y = self.flow(title,M,self.y,W-M*2,51,"bold",height=68)
        self.y += 12
        self.y = self.flow(lead,M,self.y,W-M*2,30,color=SUB,height=45)
        self.y += 27

    def tr(self, value):
        value=value[LOCALES.index(self.lang)] if isinstance(value,tuple) else value
        if self.lang=="EN":
            value=value.translate(str.maketrans({"①":"(1)","②":"(2)","③":"(3)","④":"(4)"}))
        return value

    def text(self, s, x, y, sz, weight="regular", color=BLACK, anchor="lt"):
        s=self.tr(s)
        absent=[c for c in sorted(set(s)) if not c.isspace() and missing_glyph(self.lang,weight,c)]
        if absent:
            raise ValueError(f"Missing {self.lang} glyphs on page {self.number}: {absent}")
        self.d.text((x,y), s, font=font(self.lang,sz,weight), fill=color, anchor=anchor)

    def lines(self, s, width, sz, weight):
        ft=font(self.lang,sz,weight)
        for paragraph in self.tr(s).split("\n"):
            # Keep file names, keys and Latin words intact. Chinese can wrap
            # between characters, but punctuation stays with the preceding word.
            tokens=re.findall(r"[A-Za-z0-9_./\\:+*=+-]+|[\u3400-\u9fff]|\s+|[^\s\u3400-\u9fffA-Za-z0-9_./\\:+*=+-]+",paragraph)
            if self.lang!="ZH-CN":
                tokens=re.findall(r"\S+\s*|\s+",paragraph)
            else:
                joined=[]
                for token in tokens:
                    if joined and token in "，。；：！？、）”":
                        joined[-1]+=token
                    else:
                        joined.append(token)
                tokens=joined
            line=""
            for tok in tokens:
                cand=(line+tok).lstrip()
                if ft.getlength(cand.rstrip())>width and line.strip():
                    yield line.strip()
                    line=tok.lstrip()
                else:
                    line=cand
            if line.strip(): yield line.strip()

    def flow(self,s,x,y,width,sz,weight="regular",color=BLACK,height=None):
        ft=font(self.lang,sz,weight)
        for line in self.lines(s,width,sz,weight):
            assert ft.getlength(line)<=width+2, (self.lang,self.number,line)
            self.text(line,x,y,sz,weight,color)
            y+=height or math.ceil(sz*1.43)
        return y

    def rule(self):
        self.d.line((M,self.y,W-M,self.y),fill=RULE,width=2)

    def step(self,n,title,desc):
        self.d.rounded_rectangle((M,self.y+2,M+48,self.y+49),radius=12,fill=TEAL)
        self.text(str(n), M+24,self.y+25,26,"bold","white",anchor="mm")
        x=M+65
        self.y=self.flow(title,x,self.y+3,W-M-x,35,"bold",height=49)
        self.y=self.flow(desc,x,self.y+2,W-M-x,29,color=SUB,height=42)+21

    def note(self,msg):
        self.d.line((M,self.y,M,self.y+37),fill=TEAL,width=5)
        self.y=self.flow(msg,M+19,self.y,W-2*M-19,27,color=TEAL,height=38)+24

    def label(self,msg):
        self.y=self.flow(msg,M,self.y,W-2*M,29,"bold",TEAL,height=40)+9

    def photo(self,im,cap=None,*,maxh=None,zoom=True):
        im=im.convert("RGB")
        w=W-2*M
        scale=min(w/im.width, (maxh or 900)/im.height)
        if not zoom: scale=min(scale,1)
        size=(round(im.width*scale),round(im.height*scale))
        pic=im.resize(size,LANCZOS)
        self.d.rounded_rectangle((M,self.y,W-M,self.y+size[1]+24),radius=12,fill="#E5EAE2")
        self.canvas.paste(pic,((W-size[0])//2,self.y+12))
        self.y+=size[1]+39
        if cap:
            self.y=self.flow(cap,M+5,self.y,W-2*M-10,23,color=SUB,height=34)+15

    def band(self,ims,labels,*,tall=268):
        gap=12
        width=(W-2*M-gap*(len(ims)-1))//len(ims)
        ends=[]
        for idx,(im,label) in enumerate(zip(ims,labels)):
            x=M+idx*(width+gap)
            cell=Image.new("RGB",(width,tall),"#243532")
            pic=ImageOps.contain(im.convert("RGB"),(width,tall),method=LANCZOS)
            cell.paste(pic,((width-pic.width)//2,(tall-pic.height)//2))
            self.canvas.paste(cell,(x,self.y))
            ends.append(self.flow(label,x,self.y+tall+12,width,26,"bold",height=36))
        self.y=max(ends)+24

    def code(self,lines):
        # The base line and inserted lines use separate colors. Leading spaces,
        # backslashes, and command names stay byte-for-byte copyable in the text post.
        dy=44
        self.d.rounded_rectangle((M,self.y,W-M,self.y+38+dy*len(lines)),radius=14,fill=MONO)
        for index,(line,style) in enumerate(lines):
            ft=font("EN",30,"mono")
            assert ft.getlength(line)<W-2*M-48
            self.d.text((M+24,self.y+20+dy*index),line,fill=GREEN if style else PALE,font=ft,anchor="lt")
        self.y+=60+dy*len(lines)

    def finish(self,name):
        self.rule()
        self.y+=25
        self.text("OilSkin Mask Toolkit 3.2",M,self.y,22,"mono",SUB)
        self.text({"KO":"한국어","EN":"English","ZH-CN":"简体中文"}[self.lang],W-M,self.y,22,color=SUB,anchor="rt")
        self.y+=58
        assert self.y < self.canvas.height
        directory=TARGET/self.lang
        directory.mkdir(parents=True,exist_ok=True)
        self.canvas.crop((0,0,W,self.y)).save(directory/(name+".png"),optimize=True)


@lru_cache()
def hand_examples():
    # Crops share the original UV coordinates. The black-and-white frame was
    # read back from the exported DDS. The four tool examples use the whole atlas.
    def image(name):
        with Image.open(ASSETS / "Practice_Hands" / (name + ".png")) as source:
            return source.convert("RGB")

    tools = [image(name) for name in ("demo_connected", "demo_all_colors", "demo_cells", "demo_brush")]
    return image("original"), image("reference"), image("outline"), image("overlay"), image("red_channel"), tools


def capture(key,lang):
    native=CAPTURES/lang/(key+".png")
    with Image.open(native) as source:
        return source.convert("RGB")


def fx_panel(lang):
    filename="QuickSlots.png" if lang=="KO" else "QuickSlots_EN.png"
    with Image.open(FX_DOCS/filename) as source:
        return source.convert("RGB")


def fx_character(lang):
    filename="Character.png" if lang=="KO" else "Character_EN.png"
    with Image.open(FX_DOCS/filename) as source:
        return source.convert("RGB")


def marked_screen(key,lang):
    screen=capture(key,lang)
    marks=CAPTURES/lang/"regions.json"
    return annotated(screen,json.loads(marks.read_text(encoding="utf8"))[key])


def annotated(im, boxes):
    """Add numbered highlights outside the highlighted control's center."""
    im=im.copy().convert("RGB")
    d=ImageDraw.Draw(im)
    for n,(x0,y0,x1,y1) in enumerate(boxes,1):
        x0,x1=round(x0*im.width),round(x1*im.width)
        y0,y1=round(y0*im.height),round(y1*im.height)
        d.rounded_rectangle((x0,y0,x1,y1),radius=4,outline="#FFFFFF",width=5)
        d.rounded_rectangle((x0+1,y0+1,x1-1,y1-1),radius=3,outline=TEAL,width=3)
        cx=min(im.width-17,max(17,x0-3))
        cy=min(im.height-17,max(17,y0-7))
        d.ellipse((cx-15,cy-15,cx+15,cy+15),fill=TEAL,outline="white",width=2)
        d.text((cx,cy),str(n),font=font("EN",19,"bold"),fill="white",anchor="mm")
    return im


def main():
    from guide_pages import draw_pages
    for lang in LOCALES: draw_pages(lang)


if __name__=="__main__":
    sys.modules.setdefault("render_guides",sys.modules[__name__])
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--captures", type=Path, default=CAPTURES)
    parser.add_argument("--output", type=Path, default=TARGET)
    parser.add_argument("--fx-docs", type=Path, required=True, help="KatMatcapFX_v12/Docs folder of the shared FX")
    args=parser.parse_args()
    CAPTURES, TARGET, FX_DOCS=args.captures.resolve(),args.output.resolve(),args.fx_docs.resolve()
    main()
