import sys,io,json,struct,copy,numpy as np
sys.path.insert(0,'/home/claude');sys.path.insert(0,'/home/claude/build')
from gl import load,worlds
from geo import *
import tex
from PIL import Image,ImageDraw,ImageFilter
SRC='/home/claude/app/frontend/public/avatars/'
CFG={
 'female':dict(C=(0,1.572,-0.035),R=(0.088,0.138,0.112),sk=(0.75,0.63,0.47),ypos=1.0,
   frame=dict(height=0.52,width=0.47,faceY=0.46),queen=True,kohl=0.95,wing=True),
 'male':dict(C=(0,1.576,0.016),R=(0.114,0.150,0.136),sk=(0.73,0.61,0.47),ypos=1.0,
   frame=dict(height=0.52,width=0.47,faceY=0.46),queen=False,kohl=0.7,wing=False),
}
def recolor_textures(name,j,b,c):
    out={}
    def img(i):
        bv=j['bufferViews'][j['images'][i]['bufferView']];o=bv.get('byteOffset',0)
        return Image.open(io.BytesIO(b[o:o+bv['byteLength']]))
    gs=np.array(c['sk'])
    def skin_mask(a):
        r,g,bb=a[...,0],a[...,1],a[...,2];lum=(r*.3+g*.59+bb*.11)
        return (r>g)&(g>bb)&((r-bb)>30)&(lum>90)
    # head atlas
    a=np.array(img(2).convert('RGB')).astype(np.float32)
    m=skin_mask(a)
    a2=a.copy();a2[m]=a[m]*gs
    lum=(a[...,0]*.3+a[...,1]*.59+a[...,2]*.11)
    hair=(~m)&(lum<120);hair[:230,:]=False
    a2[hair]=a[hair]*np.array([0.5,0.48,0.46])
    # remove the stock necklace chain painted on the neck region of the atlas
    sat=a.max(2)-a.min(2);chain=(lum>150)&(sat<40);chain[:230,:]=False
    chain=np.array(Image.fromarray((chain*255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5)))>0
    ok=(~chain).astype(np.float32)
    for ch in range(3):
        num=np.array(Image.fromarray(np.clip(a2[...,ch]*ok,0,255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5))).astype(np.float32)
        den=np.array(Image.fromarray((ok*255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5))).astype(np.float32)/255
        fill=num/np.maximum(den,0.05)
        a2[...,ch]=np.where(chain&(den>0.05),fill,a2[...,ch])
    if name=='female':
        yy,xx=np.mgrid[0:a2.shape[0],0:a2.shape[1]]
        iris=((xx-270)**2+(yy-67)**2)<24**2
        a2[iris]=a2[iris]*np.array([0.78,0.52,0.30])
    out[2]=a2
    # body atlas: skin -> brown, everything else (jacket) -> linen
    a=np.array(img(0).convert('RGB')).astype(np.float32);m=skin_mask(a)
    lum=(a[...,0]*.3+a[...,1]*.59+a[...,2]*.11)
    a2=a.copy();a2[m]=a[m]*gs
    nonskin=(~m)
    l=np.clip(lum/255.0,0,1)
    lin=(0.80+0.9*l)[...,None]*np.array([236,226,204.0])
    # keep structure (seams, folds) visible but lift dark cloth to linen white
    a2[nonskin]=np.clip(lin[nonskin],0,250)
    out[0]=a2
    # hair/lash atlas darker
    im4=img(4).convert('RGBA');a=np.array(im4).astype(np.float32)
    a[...,:3]*=np.array([0.5,0.48,0.46]);out[4]=a
    return out
def paint_kohl(arr,eyes,c,name):
    H,W=arr.shape[:2];im=Image.fromarray(np.clip(arr,0,255).astype(np.uint8))
    lay=Image.new('L',(W,H),0);d=ImageDraw.Draw(lay)
    for pts in eyes:
        P=np.array(pts);uv=P[:,:2]*[W,H];ctr=uv.mean(0)
        for u,v in uv: d.ellipse([u-3.2,v-3.2,u+3.2,v+3.2],fill=255)
        if c['wing']:
            x=P[:,2];k=np.argmax(np.abs(x));out=uv[k];dirv=out-ctr;dirv/=np.linalg.norm(dirv)+1e-9
            d.line([tuple(out),tuple(out+dirv*17+np.array([0,0]))],fill=255,width=4)
            # lid shadow (kohl-dark) slightly above eye
    lay=lay.filter(ImageFilter.GaussianBlur(1.1))
    black=Image.new('RGB',(W,H),(14,10,10))
    mask=lay.point(lambda v:int(v*c['kohl']))
    return np.array(Image.composite(black,im,mask)).astype(np.float32)
def png(path):
    return open(path,'rb').read()

class Builder:
    def __init__(s,j,b):
        s.j=j;s.b=bytearray(b);s.W,s.par=worlds(j);s.idx={x.get('name'):i for i,x in enumerate(j['nodes'])}
    def bv(s,data,target=None):
        while len(s.b)%4: s.b.append(0)
        o=len(s.b);s.b+=data
        d=dict(buffer=0,byteOffset=o,byteLength=len(data))
        if target:d['target']=target
        s.j['bufferViews'].append(d);return len(s.j['bufferViews'])-1
    def acc(s,arr,ctype,typ,target,minmax=False):
        v=s.bv(arr.tobytes(),target)
        a=dict(bufferView=v,componentType=ctype,count=int(len(arr)),type=typ)
        if minmax:a['min']=arr.min(0).tolist();a['max']=arr.max(0).tolist()
        s.j['accessors'].append(a);return len(s.j['accessors'])-1
    def image(s,data,mime):
        v=s.bv(data);s.j.setdefault('images',[]).append(dict(bufferView=v,mimeType=mime))
        s.j.setdefault('textures',[]).append(dict(source=len(s.j['images'])-1));return len(s.j['textures'])-1
    def material(s,name,color=(1,1,1),metal=0.0,rough=0.6,tex=None,double=True,emissive=None):
        pbr=dict(baseColorFactor=[*color,1],metallicFactor=metal,roughnessFactor=rough)
        if tex is not None:pbr['baseColorTexture']=dict(index=tex)
        m=dict(name=name,pbrMetallicRoughness=pbr,doubleSided=double)
        if emissive:m['emissiveFactor']=list(emissive)
        s.j['materials'].append(m);return len(s.j['materials'])-1
    def attach(s,bone,mesh,mat,name,ref=None):
        P,N,UV,I=mesh.arrays()
        if ref is not None:  # orient triangles outward from ref point
            cen=P[I].mean(1);fn=np.cross(P[I[:,1]]-P[I[:,0]],P[I[:,2]]-P[I[:,0]])
            if (fn*(cen-np.array(ref))).sum()<0: I=I[:,[0,2,1]]
            P,N,UV,I=M2(P,UV,I)
        bi=s.idx[bone];Wb=s.W[bi];inv=np.linalg.inv(Wb)
        Pl=(np.c_[P,np.ones(len(P))]@inv.T)[:,:3].astype(np.float32)
        Nl=N@np.linalg.inv(Wb[:3,:3]).T;Nl/=np.maximum(np.linalg.norm(Nl,axis=1,keepdims=True),1e-9)
        a_p=s.acc(Pl,5126,'VEC3',34962,True);a_n=s.acc(Nl.astype(np.float32),5126,'VEC3',34962)
        a_u=s.acc(UV.astype(np.float32),5126,'VEC2',34962)
        idx=I.astype(np.uint16).reshape(-1) if len(P)<65535 else I.astype(np.uint32).reshape(-1)
        a_i=s.acc(idx,5123 if len(P)<65535 else 5125,'SCALAR',34963)
        s.j['meshes'].append(dict(name=name,primitives=[dict(attributes=dict(POSITION=a_p,NORMAL=a_n,TEXCOORD_0=a_u),indices=a_i,material=mat)]))
        s.j['nodes'].append(dict(name=name,mesh=len(s.j['meshes'])-1))
        ni=len(s.j['nodes'])-1;s.j['nodes'][bi].setdefault('children',[]).append(ni);return ni
def M2(P,UV,I):
    m=M();m.add(P,UV,I);return m.arrays()

def build(name):
    c=CFG[name];j,b=load(SRC+f'{name}.glb');j=copy.deepcopy(j)
    bd=json.load(open(f'/tmp/{name}.json'))
    face=[m for m in bd['meshes'] if m['bl']][0]
    tx=recolor_textures(name,j,b,c)
    tx[2]=paint_kohl(tx[2],[face['bl'],face['br']],c,name)
    B=Builder(j,b)
    # replace baked textures (webp, same extension as originals)
    for i,arr in tx.items():
        im=Image.fromarray(np.clip(arr,0,255).astype(np.uint8),'RGBA' if arr.shape[2]==4 else 'RGB')
        buf=io.BytesIO();im.save(buf,'WEBP',quality=92,method=4)
        j['images'][i]['bufferView']=B.bv(buf.getvalue())
    tex.nemes('/tmp/t_nemes.png');tex.collar('/tmp/t_collar.png');tex.gold('/tmp/t_gold.png');tex.turq('/tmp/t_turq.png')
    t_nem=B.image(png('/tmp/t_nemes.png'),'image/png');t_col=B.image(png('/tmp/t_collar.png'),'image/png')
    m_nem=B.material('egypt_nemes',tex=t_nem,metal=0.15,rough=0.55)
    m_col=B.material('egypt_collar',tex=t_col,metal=0.35,rough=0.45)
    m_gold=B.material('egypt_gold',color=(0.90,0.66,0.18),metal=0.85,rough=0.30)
    m_turq=B.material('egypt_turquoise',color=(0.10,0.62,0.58),metal=0.1,rough=0.35)
    m_lap=B.material('egypt_lapis',color=(0.08,0.20,0.55),metal=0.1,rough=0.4)
    Cx,Cy,Cz=c['C'];rx,ry,rz=c['R']
    yF,yB=1.650,1.535
    def edge_y(th):return yB+(yF-yB)*((1+np.cos(th))/2)**2.2
    # ---- nemes dome
    def dome(u,v):
        th=2*np.pi*u;ye=edge_y(th);ph=np.arccos(np.clip((ye-Cy)/ry,-1,1))*v;
        return (Cx+rx*np.sin(ph)*np.sin(th),Cy+ry*np.cos(ph),Cz+rz*np.sin(ph)*np.cos(th))
    P,UV,I=grid(dome,48,14,uv=lambda u,v:(v,u*34))
    m=M();m.add(P,UV,I);B.attach('Head',m,m_nem,'nemes_cap',ref=(Cx,Cy-0.02,Cz))
    # ---- forehead band (gold) following the front edge
    def bandpath():
        pts=[]
        for k in range(0,49):
            th=np.pi*(-0.50+1.0*k/48.0);ye=edge_y(th)
            ph=np.arccos(np.clip((ye-Cy)/ry,-1,1))
            pts.append((Cx+(rx+0.004)*np.sin(ph)*np.sin(th),ye+0.0,Cz+(rz+0.004)*np.sin(ph)*np.cos(th)))
        return pts
    P,UV,I=tube(bandpath(),0.0055,8)
    m=M();m.add(P,UV,I);B.attach('Head',m,m_gold,'forehead_band',ref=None)
    # ---- uraeus: hood + head + body
    zf=Cz+(rz+0.012)*np.sin(np.arccos((yF-Cy)/ry))
    hy=yF+0.022
    m=M()
    P,UV,I=ellipsoid((0,hy,zf),(0.013,0.026,0.0065),16,12);m.add(P,UV,I)         # hood
    P,UV,I=ellipsoid((0,hy+0.032,zf+0.004),(0.0075,0.009,0.011),12,10);m.add(P,UV,I) # head
    P,UV,I=tube([(0,yF+0.004,zf),(0,yF-0.002,zf+0.006),(0,yF-0.004,zf+0.012)],0.0045,8);m.add(P,UV,I)
    P,UV,I=tube([(0,hy-0.02,zf-0.004),(0,hy-0.02,zf-0.03),(0,hy-0.012,zf-0.06),(0,hy,zf-0.09)],[0.007,0.0055,0.0045,0.003],8);m.add(P,UV,I)
    B.attach('Head',m,m_gold,'uraeus',ref=(0,hy,zf-0.02))
    # ---- wesekh collar: bezier yoke from the neck ring to a per-model outer edge that clears the torso
    G=dict(female=dict(zc=-0.020,zn=-0.030,Rx=0.225,Rf=0.115,Rb=0.105,yf=1.285,ys=1.340,yb=1.340),
           male=dict(zc=0.035,zn=0.015,Rx=0.245,Rf=0.150,Rb=0.115,yf=1.270,ys=1.335,yb=1.335))[name]
    def cpts(th):
        cf=max(np.cos(th),0);cb=max(-np.cos(th),0)
        I=np.array([0.052*np.sin(th),1.442-0.014*cf,G['zn']+0.052*np.cos(th)])
        O=np.array([G['Rx']*np.sin(th),G['ys']+(G['yf']-G['ys'])*cf**1.2+(G['yb']-G['ys'])*cb,G['zc']+(G['Rf'] if np.cos(th)>0 else G['Rb'])*np.cos(th)])
        Mi=(I+O)/2+np.array([0,0.05*abs(np.sin(th))+0.018,0]);return I,Mi,O
    def col(u,v):
        I,Mi,O=cpts(2*np.pi*u);return tuple((1-v)**2*I+2*v*(1-v)*Mi+v**2*O)
    P,UV,I_=grid(col,72,22,uv=lambda u,v:(u*6,v))
    m=M();m.add(P,UV,I_);B.attach('Bip01_Spine2',m,m_col,'wesekh_collar',ref=(0,1.20,G['zc']))
    COLP=np.array(P)
    pts=[col(k/72.0,1.0) for k in range(73)]
    P,UV,I_=tube(pts,0.0045,8);m=M();m.add(P,UV,I_);B.attach('Bip01_Spine2',m,m_gold,'collar_rim',ref=None)
    # (lappets were created before the collar existed; re-seated below)
    # ---- lappets (hang over shoulders), tail
    ytop=1.585;ybot=1.350
    wid=0.060 if name=='female' else 0.068
    for side in (-1,1):
        def lap(u,v,side=side):   # u inner->outer, v top->bottom
            y=ytop+(ybot-ytop)*v
            xin=side*(rx*0.99-(rx*0.99-0.072)*v**0.8)
            x=xin+side*wid*u*(1+0.35*v)
            z=Cz-0.030+0.125*v**1.15+(0.012 if name=='male' else 0)*v+0.010*np.sin(np.pi*u)
            d=np.hypot(COLP[:,0]-x,COLP[:,1]-y);near=(d<0.014)&(COLP[:,2]>G['zn']-0.01)
            if near.any(): z=max(z,COLP[near,2].max()+0.016)
            return (x,y,z)
        P,UV,I=grid(lap,6,18,uv=lambda u,v:(u,(1-v)*(ytop-ybot)/0.0125))
        m=M();m.add(P,UV,I);B.attach('Bip01_Spine2',m,m_nem,f'lappet_{side}',ref=None)
        pts=[]
        for t in np.linspace(0.0,1.0,8):
            pts.append(lap(t,1.0,side))
        pts=[(p[0],p[1]-0.002,p[2]) for p in pts]
        P,UV,I=tube(pts,0.0055,8);m=M();m.add(P,UV,I);B.attach('Bip01_Spine2',m,m_gold,f'lappet_hem_{side}',ref=None)
    # back tail
    def tail(u,v):
        y=1.545+(1.40-1.545)*v;x=(u-0.5)*(0.085-0.02*v)
        z=Cz-rz-0.004-0.045*v+0.0;return (x,y,z)
    P,UV,I=grid(tail,5,10,uv=lambda u,v:(u,(1-v)*0.145/0.0125))
    m=M();m.add(P,UV,I);B.attach('Bip01_Spine2',m,m_nem,'nemes_tail',ref=None)
    # ---- earrings (queen): gold ring with turquoise drop
    if c['queen']:
        for side in (-1,1):
            ex=side*0.081;ez=Cz+0.027;ey=1.545
            m=M();P,UV,I=tube([(ex+side*0.004,ey+0.008*np.sin(a),ez+0.008*np.cos(a)) for a in np.linspace(0,2*np.pi,17)],0.0016,6);m.add(P,UV,I)
            B.attach('Head',m,m_gold,f'earring_{side}',ref=None)
            m=M();P,UV,I=ellipsoid((ex+side*0.006,ey-0.016,ez),(0.0045,0.009,0.0045),10,8);m.add(P,UV,I)
            B.attach('Head',m,m_turq,f'earring_gem_{side}',ref=(ex,ey-0.016,ez))
    # ---- armlets and bracelets
    for sd,tag in ((-1,'R'),(1,'L')):
        for bone,child,frac,rad,nm in ((f'Bip01_{tag}_UpperArm',f'Bip01_{tag}_Forearm',0.35,0.058,'armlet'),(f'Bip01_{tag}_Forearm',f'Bip01_{tag}_Hand',0.78,0.040,'bracelet')):
            p0=B.W[B.idx[bone]][:3,3];p1=B.W[B.idx[child]][:3,3];ctr=p0+(p1-p0)*frac;ax_=(p1-p0)/np.linalg.norm(p1-p0)
            ref=np.array([0,0,1.0]);u_=np.cross(ax_,ref);u_/=np.linalg.norm(u_);v_=np.cross(ax_,u_)
            def ring(a,w,ctr=ctr,ax_=ax_,u_=u_,v_=v_,rad=rad):
                return ctr+ax_*w+rad*(np.cos(a)*u_+np.sin(a)*v_)
            P,UV,I=grid(lambda uu,vv:ring(2*np.pi*uu,(vv-0.5)*0.032),24,2,uv=lambda uu,vv:(uu*8,vv))
            m=M();m.add(P,UV,I);B.attach(bone,m,m_col,f'{nm}_{tag}',ref=tuple(ctr))
    # ---- false beard (king)
    if not c['queen']:
        by=1.500;bz=Cz+rz-0.020
        path=[(0,by,bz),(0,by-0.030,bz+0.003),(0,by-0.062,bz+0.010),(0,by-0.094,bz+0.024),(0,by-0.116,bz+0.040)]
        P,UV,I=tube(path,[0.013,0.014,0.014,0.015,0.016],10,uvscale=4)
        m=M();m.add(P,UV,I);B.attach('Head',m,m_nem,'false_beard',ref=None)
    # framing hint for the renderer
    j['scenes'][0]['extras']=dict(egyptFrame=c['frame'])
    j.setdefault('extensionsUsed',[])
    if 'KHR_materials_emissive_strength' in j['extensionsUsed']:pass
    j['buffers'][0]['byteLength']=len(B.b)
    out=f'/tmp/out_{name}.glb'
    jb=json.dumps(j,separators=(',',':')).encode();jb+=b' '*((4-len(jb)%4)%4)
    bb=bytes(B.b)+b'\0'*((4-len(B.b)%4)%4)
    open(out,'wb').write(struct.pack('<III',0x46546C67,2,12+8+len(jb)+8+len(bb))+struct.pack('<II',len(jb),0x4E4F534A)+jb+struct.pack('<II',len(bb),0x004E4942)+bb)
    print(out,len(bb))
build(sys.argv[1])
