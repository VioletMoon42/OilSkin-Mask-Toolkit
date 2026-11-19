from pathlib import Path
import struct
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

root=Path(__file__).resolve().parent/"neutral/Mods/Practice"
root.mkdir(parents=True,exist_ok=True)
scale=2
size=512*scale

# Original, purpose-drawn UV islands; all vertices below use a 512-square design grid.
def filled(shape):
    image=Image.new("L",(size,size))
    vertices=[]
    for action,coords in shape:
        points=np.array(coords).reshape((-1,2))*scale
        if action=="curveto":
            start=np.array(vertices[-1]);p1,p2,end=points
            for t in np.linspace(0,1,17)[1:]:
                vertices.append(tuple((1-t)**3*start+3*(1-t)**2*t*p1+3*(1-t)*t*t*p2+t**3*end))
        else:
            vertices.append(tuple(points[0]))
    ImageDraw.Draw(image).polygon(vertices,fill=255)
    image.info["vertices"]=vertices
    return image

hand=filled([
    ("moveto",(96,322)), ("curveto",(96,294,99,274,92,250)), ("curveto",(88,229,65,197,58,176)),
    ("curveto",(52,161,58,154,65,155)), ("curveto",(74,155,80,168,87,177)),
    ("curveto",(96,192,104,198,109,196)), ("curveto",(116,191,109,150,105,124)),
    ("lineto",(97,72)), ("curveto",(95,56,103,52,110,57)), ("curveto",(116,61,120,79,123,91)),
    ("lineto",(141,144)), ("curveto",(144,151,147,150,147,141)), ("lineto",(144,54)),
    ("curveto",(143,36,150,28,157,33)), ("curveto",(163,34,165,49,165,60)),
    ("lineto",(174,140)), ("curveto",(174,146,178,147,180,138)), ("lineto",(190,65)),
    ("curveto",(193,47,198,39,205,42)), ("curveto",(214,44,212,57,210,73)),
    ("lineto",(203,151)), ("curveto",(202,160,205,162,209,155)), ("lineto",(231,97)),
    ("curveto",(236,84,242,81,248,85)), ("curveto",(255,88,250,104,247,116)), ("lineto",(230,175)),
    ("curveto",(225,197,222,219,213,238)), ("curveto",(200,263,191,279,189,300)), ("lineto",(187,322))
])

def rounded(points):
    return filled([("moveto",points[0])]+[("lineto",p) for p in points[1:]])

sleeve=rounded([(292,75),(342,35),(386,57),(421,44),(473,78),(450,142),(421,134),(409,242),(304,242),(313,138),(285,147),(265,111)])
cuff=rounded([(45,347),(196,343),(208,386),(57,394)])
trim=rounded([(257,290),(475,267),(481,301),(260,326)])
patch=rounded([(270,358),(412,347),(461,399),(430,457),(293,478),(261,420)])
yy,xx=np.indices((size,size),dtype=np.float32)
x=xx/scale;y=yy/scale
rng=np.random.default_rng(19)
noise=rng.normal(0,1.25,(size,size)).astype(np.float32)
rgb=np.zeros((size,size,3),dtype=np.float32)
rgb[:]=np.array([52,69,76])
def shade(mask,color,light):
    a=np.asarray(mask,dtype=np.float32)[:,:,None]/255
    rgb[:]=rgb*(1-a)+(np.array(color)+light[:,:,None])*a
for piece,base in [(sleeve,[64,103,116]),(cuff,[58,85,101]),(trim,[172,144,94]),(patch,[73,100,97])]:
    shape=np.asarray(piece)
    cloth=(6*np.sin(x*.075+y*.025)+.9*np.sin(x*3)+.85*np.cos((x+y)*1.4)+noise)
    shade(piece,base,cloth)
    pad=np.asarray(piece.filter(ImageFilter.MinFilter(15)))
    edge=(shape>130)&(pad<127)
    rgb[edge]*=.82
skinlight=9-12*((x-161)/119)**2-5*((y-195)/146)**2+noise*.55
swatch=Image.new("L",(size,size))
ImageDraw.Draw(swatch).ellipse((63*scale,55*scale,89*scale,91*scale), fill=255)
shade(swatch,[222,174,152],3+noise*.55)
shade(hand,[222,174,152],skinlight)
atlas=Image.fromarray(np.uint8(np.clip(rgb,0,255)))
draw=ImageDraw.Draw(atlas)
def line(points,color,width):
    draw.line([(round(a*scale),round(b*scale)) for a,b in points],fill=color,width=round(width*scale),joint="curve")
for points in [[(109,184),(118,191),(126,205),(130,224)],[(119,218),(133,215),(151,203),(166,188)],[(129,175),(143,173),(162,173),(185,160)],[(108,290),(123,291),(153,286),(177,282)]]:
    line(points,(195,149,132),1.1)
for xx0,yy0 in [(111,80),(153,58),(201,65),(242,101)]:
    line([(xx0-4,yy0+11),(xx0,yy0+12),(xx0+3,yy0+11)],(195,151,134),1)
for points in [[(282,109),(304,95),(313,109)],[(301,227),(405,224)],[(310,233),(404,230)],[(62,381),(196,375)],[(266,312),(472,287)],[(281,400),(305,461),(415,442),(447,401)]]:
    line(points,(172,167,137),1.7)
atlas.transpose(Image.Transpose.ROTATE_270).save(root/"Body_Diffuse.dds",pixel_format="DXT1")
ImageOps.colorize(atlas.convert("L"),"#3a2444","#f2c9d8").transpose(Image.Transpose.ROTATE_270).save(root/"Ribbon_Diffuse.dds",pixel_format="DXT1")
hand.transpose(Image.Transpose.ROTATE_270).convert("RGB").save(root/"Skin_Mask.dds",pixel_format="DXT1")
(root.parents[1]/"hand_outline.json").write_text(json.dumps([[round(size-1-y),round(x)] for x,y in hand.info["vertices"]]),encoding="utf8")
# ZZZ uses packed normal data. The tutorial starts from exact neutral gray in
# all three RGB channels. Uncompressed 8-bit UNORM keeps those integers intact.
normal = Image.new("RGBA",(size,size),(128,128,128,255))
normal.save(root/"Body_Normal.dds")
with Image.open(root/"Body_Normal.dds") as decoded:
    assert decoded.getextrema() == ((128,128),(128,128),(128,128),(255,255))
    # Same hand crop used by the guide artwork's source-image set.
    decoded.convert("RGB").crop((343,42,1003,582)).resize((378,309),Image.Resampling.LANCZOS).save(
        Path(__file__).resolve().parent/"reference.png",optimize=True)

# Make actual referenceable index/UV buffers for the teaching draw. Body is a
# practice atlas with four pieces; triangle centers for the palm follow its mask.
indices=[];uv=[];rows=[]
for label,mask in [("Sleeve",sleeve),("Hands",hand),("Trim",trim),("Cuff",cuff)]:
    start=len(indices)
    bitmap=np.asarray(mask)
    for row in range(0,512-12,12):
        for col in range(0,512-12,12):
            for tri in [[(0,0),(12,0),(12,12)],[(0,0),(12,12),(0,12)]]:
                cx=col+sum(p[0] for p in tri)//3;cy=row+sum(p[1] for p in tri)//3
                if bitmap[cy*scale,cx*scale]<127: continue
                for dx,dy in tri:
                    indices.append(len(uv));uv.append(((col+dx)/512,(row+dy)/512))
    rows.append((label,len(indices)-start,start))
(root/"Body.ib").write_bytes(np.array(indices,dtype="<u2").tobytes())
(root/"Body_TexCoord.buf").write_bytes(b"".join(struct.pack("<4xee12x",1-v,u) for u,v in uv))
ini=(
    "; Original practice atlas for the OilSkin Mask Toolkit.\n"
    "[TextureOverrideBody]\nhash = 00000000\nhandling = skip\n"
    "ib = ResourceBodyIB\nvb1 = ResourceBodyTexCoord\n"
    "Resource\\ZZMI\\Diffuse = ref ResourceBodyDiffuse\n"
    "Resource\\ZZMI\\NormalMap = ref ResourceBodyNormalMap\n"
    "run = CommandList\\ZZMI\\SetTextures\n"
    +''.join(f"; {name}\ndrawindexed = {count}, {start}, 0\n" for name,count,start in rows)
    +"\n[ResourceBodyIB]\ntype = Buffer\nformat = DXGI_FORMAT_R16_UINT\nfilename = Body.ib\n"
    +"\n[ResourceBodyTexCoord]\ntype = Buffer\nstride = 20\nfilename = Body_TexCoord.buf\n"
    +"\n[ResourceBodyDiffuse]\nfilename = Body_Diffuse.dds\n"
    +"\n[ResourceBodyNormalMap]\nfilename = Body_Normal.dds\n"
    # A second texture, so the toolkit offers more than one texture button.
    +"\n[TextureOverrideRibbon]\nhash = 11111111\nhandling = skip\n"
    +"ib = ResourceBodyIB\nvb1 = ResourceBodyTexCoord\n"
    +"Resource\\ZZMI\\Diffuse = ref ResourceRibbonDiffuse\n"
    +"run = CommandList\\ZZMI\\SetTextures\n; Ribbon\ndrawindexed = 279, 2700, 0\n"
    +"\n[ResourceRibbonDiffuse]\nfilename = Ribbon_Diffuse.dds\n")
(root/"Practice.ini").write_text(ini,encoding="utf8")
print(rows)
