"""Reviewed, approximate 378x243 OEM Hero body masks. Not BMW paint geometry.

Each model has its own roof/windscreen, lamps, wheel and silhouette landmarks.
Transparent pixels and very dark pixels are additionally excluded at build time.
Mask data only is shipped; repainting is performed by native app code.
"""
from PIL import Image,ImageDraw
from mods.id6_vehicle_catalog import MODELS

# front x, roof left x/y, roof right x, rear x, windshield bottom y,
# lamp centre y, right lamp x, front wheel x/y, rear wheel x/y, body bottom y.
LANDMARKS={
 'F20':(40,142,56,273,351,110,150,207,248,190,339,163,207),
 'F30':(27,129,51,270,358,109,145,207,255,188,348,160,209),
 'F48':(27,139,34,273,354,95,125,211,253,180,347,155,207),
 'G01':(27,139,28,275,365,90,121,211,250,178,355,149,207),
 'G20':(20,139,43,275,357,101,139,209,250,186,346,158,210),
 'G30':(15,123,53,271,363,112,149,208,254,191,355,163,212),
 'F06':(21,136,58,283,367,113,146,212,256,190,357,166,210),
 'F12':(22,143,65,286,366,118,147,212,254,191,356,165,211),
 'F13':(17,129,62,280,366,115,146,205,247,191,356,166,210),
 'F15':(17,140,20,278,364,80,120,211,253,175,355,154,213),
 'F16':(21,144,20,282,365,80,120,214,261,176,354,154,213),
 'F21':(38,141,56,272,351,110,150,207,248,190,339,163,207),
 'F22':(33,137,56,272,355,111,150,213,258,189,347,161,210),
 'F23':(30,141,63,276,359,118,149,213,258,190,349,163,211),
 'F31':(28,137,52,275,359,110,146,212,256,189,350,160,208),
 'F32':(23,137,60,281,366,114,148,215,256,191,357,164,213),
 'F33':(19,138,67,283,366,121,148,210,250,192,357,166,212),
 'F34':(24,141,41,279,363,103,137,217,265,187,353,157,209),
 'F36':(22,133,60,276,366,114,148,211,250,191,357,164,211),
 'F39':(26,141,34,275,362,95,123,211,255,180,352,152,209),
 'F40':(33,143,38,268,354,97,128,211,256,181,346,155,208),
 'F44':(30,136,34,264,354,94,126,213,263,183,347,155,211),
 'F45':(28,140,32,274,355,94,130,215,255,183,347,154,210),
 'F46':(27,137,32,280,365,94,130,214,254,183,357,155,210),
 'F52':(33,137,59,268,355,112,148,211,254,189,346,162,211),
 'F90':(17,121,53,271,365,112,149,214,263,193,356,166,215),
 'F97':(23,156,13,287,364,71,111,215,255,162,350,136,210),
 'F98':(22,159,13,290,364,71,111,215,255,162,350,136,210),
}
GLASS_OVERRIDES={
 'F15':([(140,30),(267,29),(261,78),(99,78)],[(279,30),(307,29),(329,45),(342,71),(281,87),(277,77)]),
 'F16':([(145,30),(272,29),(265,78),(106,78)],[(283,30),(311,30),(334,47),(344,72),(285,87),(281,77)]),
 'F97':([(155,23),(273,23),(266,71),(105,71)],[(281,24),(307,23),(330,38),(341,63),(280,78)]),
 'F98':([(157,24),(275,24),(268,71),(105,71)],[(283,25),(309,25),(332,40),(342,64),(282,78)]),
}
BADGES={'G01':(111,114),'G20':(117,127),'G30':(108,140),'F15':(106,115),'F16':(106,114),
        'F22':(119,140),'F23':(120,141),'F40':(123,124),'F44':(125,120),
        'F52':(118,143),'F90':(108,140),'F97':(114,101),'F98':(114,101)}

def regions(model):
    fx,rx,ry,rr,rear,wb,ly,lx,wx,wy,bx,by,bottom=LANDMARKS[model]
    suv=model in ('F48','G01','F15','F16','F39','F40','F44','F45','F46','F97','F98')
    body=[(fx,ly+8),(fx+9,ly-19),(rx-28,wb+2),(rx-6,ry+9),(rx+21,ry),
          (rr-16,ry-2),(rr+13,ry+6),(rear-20,ry+24),(rear-4,wb+8),
          (rear+2,by-7),(rear-1,by+17),(bx-6,by+29),(wx+17,wy+23),
          (wx-18,bottom),(fx+18,bottom-6),(fx-2,ly+28)]
    glass=[(rx+1,ry+11),(rr-20,ry+9),(rr-9,ry+18),(rr-13,wb-3),(rx-23,wb+1),(rx-17,wb-10)]
    sideglass=[(rr+2,ry+13),(rr+19,ry+10),(rear-27,ry+29),(rear-13,wb-3),
               (rr+8,wb+5),(rr,wb-1)]
    # Lamps and grille are protected separately from body-coloured bumper lips.
    protected=[glass,sideglass,
        [(fx+5,ly-9),(fx+30,ly-3),(fx+32,ly+10),(fx+2,ly+4)],
        [(lx-25,ly-1),(lx+25,ly-11),(lx+37,ly-9),(lx+28,ly+8),(lx-24,ly+12)],
        [(fx+38,ly+2),(lx-29,ly+1),(lx-32,ly+25),(fx+37,ly+23)],
        [(fx+31,bottom-29),(lx-24,bottom-28),(lx-18,bottom-10),(fx+37,bottom-10)],
        [(fx+1,bottom-29),(fx+29,bottom-25),(fx+32,bottom-11),(fx+2,bottom-13)],
        [(lx-24,bottom-31),(lx+28,bottom-37),(lx+30,bottom-19),(lx-19,bottom-10)]]
    if model in GLASS_OVERRIDES:protected[:2]=GLASS_OVERRIDES[model]
    if suv:
        protected.append([(fx+8,ly+24),(fx+25,ly+21),(fx+29,ly+31),(fx+12,ly+36)])
        protected.append([(lx+6,ly+24),(lx+24,ly+17),(lx+26,ly+30),(lx+8,ly+36)])
    wheels=[(wx-21,wy-44,wx+20,wy+43),(bx-14,by-33,bx+13,by+32)]
    if model in GLASS_OVERRIDES:wheels[0]=(wx-21,wy-53,wx+20,wy+53)
    points=[(wx,wy),(bx,by),((rx+rr)//2,ry+26),(rr+13,ry+27),(fx+14,ly),(lx,ly+2),((fx+38+lx-29)//2,ly+13),(0,0)]
    return body,protected,wheels,points

def make_mask(model,art):
    assert art.size==(378,243)
    mask=Image.new('L',art.size);d=ImageDraw.Draw(mask)
    if model in ('F20','F21'):
        # Preserve the individually refined r23 F20 body geometry.
        for poly in [
          [(49,134),(75,121),(126,111),(267,103),(267,117),(246,131),(224,143),(207,145),(176,155),(71,149)],
          [(132,65),(158,55),(226,54),(278,61),(295,65),(280,67),(225,62),(163,63),(138,70)],
          [(43,158),(90,167),(181,163),(230,148),(230,179),(217,186),(189,198),(112,200),(58,190),(43,176)],
          [(277,61),(300,66),(319,75),(330,88),(334,98),(344,110),(352,127),(350,154),(344,141),(335,137),(325,144),(322,164),(315,176),(272,199),(272,170),(263,152),(250,151),(243,162),(236,183),(229,195),(231,163),(237,144),(258,135),(269,112),(272,83)],
          [(263,67),(279,65),(278,114),(270,134),(254,139),(262,113)],[(96,91),(108,90),(119,97),(107,102),(98,99)]]:d.polygon(poly,fill=255)
        for poly in [
          [(149,68),(245,65),(267,76),(265,104),(142,112),(126,105)],
          [(278,76),(291,71),(312,84),(320,106),(294,113),(278,108)],[(314,82),(329,90),(333,104),(322,108)],
          [(49,138),(66,142),(70,156),(47,151)],[(183,148),(210,142),(235,141),(232,153),(212,163),(183,162)],
          [(80,153),(171,151),(171,172),(80,172)],[(93,194),(163,193),(165,203),(97,204)],
          [(45,181),(70,181),(75,194),(44,191)],[(177,181),(223,171),(226,185),(178,194)]]:d.polygon(poly,fill=0)
        for box in [(228,150,268,230),(327,132,351,194),(119,140,129,150)]:d.ellipse(box,fill=0)
        points=[(195,85),(300,93),(325,98),(248,190),(339,163),(58,149),(205,155),(125,160),(10,10)]
    else:
        body,protected,wheels,points=regions(model);d.polygon(body,fill=255)
        for poly in protected:d.polygon(poly,fill=0)
        for box in wheels:d.ellipse(box,fill=0)
        # Preserve badge and bright chrome rather than tinting the whole silhouette.
        fx,rx,ry,rr,rear,wb,ly,lx,*_=LANDMARKS[model]
        # The tiny blue/white badge is located from the original pixels below.
        if model in BADGES:
            x,y=BADGES[model];d.ellipse((x-3,y-3,x+3,y+3),fill=0)
    pixels=list(mask.getdata());source=list(art.convert('RGBA').getdata())
    pixels=[m if a>240 and max(r,g,b)>18 and min(r,g,b)<230 else 0 for m,(r,g,b,a) in zip(pixels,source)]
    mask.putdata(pixels)
    assert sum(bool(v) for v in pixels)>4000,model
    assert all(mask.getpixel(p)==0 for p in points),(model,points)
    return mask,points

def encode_mask(mask):
    pixels=list(mask.getdata());bits=bytearray((len(pixels)+7)//8)
    for i,v in enumerate(pixels):
        if v:bits[i//8]|=1<<(i%8)
    return b'ID6M\x7a\x01\xf3\x00'+bytes(bits)
