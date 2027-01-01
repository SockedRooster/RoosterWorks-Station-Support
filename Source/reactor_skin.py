"""Shared reactor trim sheet. Each quadrant has independent colour, gloss and relief."""
import copy
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from normal_tools import save_normal_dds

def write_skin(models):
    size=1024
    atlas=Image.new('RGBA',(2*size,2*size))
    normals=np.empty((2*size,2*size,3),np.uint8)
    rng=np.random.default_rng(316)
    font=lambda n:ImageFont.truetype('C:/Windows/Fonts/bahnschrift.ttf',n)
    for tile,title in enumerate(('SHIELD','COOLANT','EXCHANGER','DRIVE')):
        base=[(166,177,177),(201,202,183),(57,72,78),(71,84,86)][tile]
        panel=Image.new('RGB',(size,size),base)
        relief=Image.new('L',panel.size,126)
        d=ImageDraw.Draw(panel); h=ImageDraw.Draw(relief)
        ink=(33,47,53); light=(208,216,207); amber=(208,152,66)
        d.rounded_rectangle((24,24,1000,1000),36,outline=ink,width=10)
        h.rounded_rectangle((24,24,1000,1000),36,outline=78,width=8)
        d.rectangle((84,94,934,188),fill=ink)
        d.text((108,100),title,font=font(64),fill=light)
        d.text((705,120),f'RW / 0{tile+1}',font=font(33),fill=amber)
        if tile==0:
            for y in range(246,790,80):
                pts=[(90,y),(312,y),(353,y+26),(668,y+26),(709,y),(931,y)]
                d.line(pts,fill=(119,136,139),width=6);h.line(pts,fill=165,width=8)
        elif tile==1:
            for y in range(240,800,34):
                d.line((119,y,235 if y%68==36 else 182,y),fill=ink,width=6)
            d.polygon([(440,620),(530,480),(620,620),(567,620),(567,719),(493,719),(493,620)],fill=(78,122,139))
            d.text((337,265),'RETURN',font=font(65),fill=ink)
        elif tile==2:
            for y in range(240,780,44):
                d.rounded_rectangle((102,y,915,y+26),12,fill=ink)
                h.rounded_rectangle((102,y,915,y+26),12,fill=66)
                d.line((129,y+4,886,y+4),fill=(129,146,147),width=5)
        else:
            for i in range(3):
                x=242+270*i
                d.ellipse((x-68,325,x+68,461),fill=ink,outline=light,width=8)
                d.ellipse((x-41,352,x+41,434),fill=[amber,(76,143,143),light][i])
                h.ellipse((x-69,325,x+69,461),outline=175,width=10)
            for y in range(566,780,54):
                d.line((118,y,884,y),fill=ink,width=14);h.line((118,y,884,y),fill=83,width=14)
        d.rectangle((94,836,928,853),fill=amber)
        d.text((99,880),['CASSETTE   /   LIFT POINT','LEVEL   /   SIGHT PORT','PLATE PACK   /   HX','PUMP   /   SERVICE'][tile],font=font(38),fill=ink if tile<2 else light)
        for x in (51,973):
            for y in (55,969):
                d.ellipse((x-13,y-13,x+13,y+13),fill=(103,116,117),outline=light,width=3)
                d.line((x-7,y+4,x+7,y-4),fill=ink,width=4)
                h.ellipse((x-13,y-13,x+13,y+13),fill=155)
        brushed=rng.normal(0,1.1,(size,1))+rng.normal(0,1.3,(size,size))
        color=Image.fromarray(np.uint8(np.clip(np.asarray(panel)+brushed[:,:,None],0,255)))
        color.putalpha(Image.fromarray(np.uint8(np.clip(86+brushed*4+np.asarray(relief,dtype=float)-126,0,255))))
        x=(tile%2)*size;y=(tile//2)*size
        atlas.paste(color,(x,y))
        dy,dx=np.gradient(np.asarray(relief.filter(ImageFilter.GaussianBlur(2)),dtype=float)/36)
        v=np.stack((-dx,dy,np.ones_like(dx)),axis=-1)
        normals[y:y+size,x:x+size]=np.uint8((v/np.linalg.norm(v,axis=-1,keepdims=True)*.5+.5)*255)
    atlas.save(models/'rwss_reactor_skin.png')
    save_normal_dds(normals,models/'rwss_reactor_skin_NRM.dds')

def add_skin(model):
    mat=copy.deepcopy(next(m for m in model.materials if m['name']=='RWSS_white'))
    mat['name']='RWSS_reactor_skin'
    for prop,suffix,kind in [('_MainTex','',0),('_BumpMap','_NRM',1)]:
        mat['properties'][prop]['index']=len(model.textures)
        model.textures.append(dict(name='rwss_reactor_skin'+suffix,type=kind))
    model.materials.append(mat)

def tile_uv(tile,u,v):
    if tile in (0,2):
        u=1-u
    return ((tile%2+.004+.992*u)/2,(1-tile//2+.004+.992*v)/2)
