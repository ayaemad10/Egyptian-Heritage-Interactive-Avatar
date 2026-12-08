import numpy as np
from PIL import Image, ImageDraw, ImageFilter
rng=np.random.default_rng(7)
def noise(img,a=10):
    arr=np.array(img.convert('RGB')).astype(np.int16)
    arr+=rng.integers(-a,a+1,arr.shape[:2])[...,None]
    return Image.fromarray(np.clip(arr,0,255).astype(np.uint8))
def nemes(path):
    W,H=128,64   # rows are the repeat direction (v)
    im=Image.new('RGB',(W,H));d=ImageDraw.Draw(im)
    for y in range(H):
        if y<38: c=(26,72,150)      # lapis
        elif y<44: c=(200,158,48)  # gold
        elif y<50: c=(14,36,88)    # navy
        elif y<58: c=(214,170,52)  # gold
        else: c=(14,36,88)
        d.line([(0,y),(W,y)],fill=c)
    im=noise(im,9);im.save(path)
def collar(path):
    W,H=512,256  # u across (repeats around the neck), v radial 0(inner)..1(outer)
    im=Image.new('RGB',(W,H),(14,36,88));d=ImageDraw.Draw(im)
    gold=(214,168,48);lap=(26,72,160);turq=(36,178,170);navy=(12,30,78);red=(170,60,40)
    def band(y0,y1,c): d.rectangle([0,y0,W,y1],fill=c)
    band(0,10,gold);band(10,40,lap);band(40,46,gold)
    for x in range(0,W,16): d.ellipse([x+2,48,x+14,70],fill=turq,outline=gold)
    band(74,80,gold);band(80,110,navy)
    for x in range(0,W,16): d.polygon([(x+8,84),(x+14,96),(x+8,108),(x+2,96)],fill=gold)
    band(110,116,gold);band(116,150,turq)
    for x in range(0,W,8): d.rectangle([x+1,120,x+6,146],fill=(30,150,145))
    band(150,156,gold)
    for x in range(0,W,16): d.ellipse([x+2,160,x+14,182],fill=lap,outline=gold)
    band(186,192,gold)
    # outer fringe of drops
    for x in range(0,W,16):
        d.polygon([(x+1,194),(x+15,194),(x+8,250)],fill=gold if (x//16)%2==0 else lap,outline=gold)
    im=noise(im,8).filter(ImageFilter.GaussianBlur(0.4));im.save(path)
def gold(path):
    im=Image.new('RGB',(32,32),(214,168,48));noise(im,6).save(path)
def turq(path):
    im=Image.new('RGB',(32,32),(36,170,160));noise(im,6).save(path)
if __name__=='__main__':
    nemes('/tmp/t_nemes.png');collar('/tmp/t_collar.png')
