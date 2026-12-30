"""Sai'nin üç boyutlu modeli ve stüdyo ışığı. Her parça aynı çerçevede ayrı katman olarak çizilir (88 x 82 birim, y aşağı)."""
import sys, numpy as np
from PIL import Image
F=np.float32
X0,Y0,W,H=-3.,-2.,94.,82.   # çerçeve (çizim birimi)
FEET=76.
YAW,PITCH=np.radians(-17),np.radians(7)
def norm(v): return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-6)
def ell(p,c,r):
    q=p-np.array(c,F); r=np.array(r,F)
    k0=np.linalg.norm(q/r,axis=-1); k1=np.linalg.norm(q/(r*r),axis=-1)
    return k0*(k0-1)/np.maximum(k1,1e-5)
def cap(p,a,b,ra,rb=None):
    a=np.array(a,F);b=np.array(b,F);rb=ra if rb is None else rb
    pa=p-a;ba=b-a;h=np.clip((pa@ba)/(ba@ba),0,1)
    return np.linalg.norm(pa-h[...,None]*ba,axis=-1)-(ra+(rb-ra)*h)
def smin(a,b,k):
    h=np.maximum(k-np.abs(a-b),0)/k; return np.minimum(a,b)-h*h*k*.25
def smax(a,b,k): return -smin(-a,-b,k)
def cyl(p,c,r,h,rd):
    q=p-np.array(c,F); d=np.stack([np.hypot(q[...,0],q[...,2])-r+rd,np.abs(q[...,1])-h+rd],-1)
    return np.minimum(d.max(-1),0)+np.linalg.norm(np.maximum(d,0),axis=-1)-rd
def groove(d,plane,w,depth): return d+depth*np.exp(-(plane/w)**2)
# --- parçalar: model uzayı x sağ, y yukarı (ayak 0), z izleyiciye
def body(p):
    d=ell(p,(25,25,0),(20.5,16.8,15)); d=smin(d,ell(p,(38,27,0),(14,15.5,14)),9)
    d=smin(d,ell(p,(14,22,0),(11,13.5,13)),6)
    x,y=p[...,0],p[...,1]
    d=groove(d,x-(29.5-.018*(y-24)**2),.75,.75)          # omuz zırhı
    d=groove(d,x-(15.5+.02*(y-26)**2),.7,.55)            # kalça zırhı
    return d*.85
def leg(cx,cz):
    def f(p):
        d=cap(p,(cx,16,cz*.8),(cx,5.5,cz),6.6,5.7); d=smin(d,ell(p,(cx+.6,3.2,cz),(6.9,3.9,6.6)),3)
        return smax(d,-p[...,1],1.4)
    return f
def nails(cx,cz):
    def f(p):
        d=1e3
        for a in (-.2,.55,1.25):
            d=np.minimum(d,ell(p,(cx+.6+6.2*np.cos(a),2.5,cz+5.9*np.sin(a)),(1.5,1.9,1.5)))
        return d
    return f
def head(p):
    d=ell(p,(45,34.5,0),(18.6,19.8,15.8)); d=smin(d,ell(p,(66,24.5,0),(12.6,12,11.6)),13)
    d=smin(d,ell(p,(48,20.5,0),(14,8.5,11.5)),7)
    x,y,z=p[...,0],p[...,1],p[...,2]
    d=smin(d,ell(p,(53.5,41.6,10.2),(6.2,2.6,4.6)),4)    # kaş
    d=smax(d,-ell(p,(74.6,28.4,8.2),(1.7,2.2,2.6)),1.2)  # burun deliği
    return d*.9
def ear(cx,cz,lean):
    def f(p):
        q=p-np.array((cx,46,cz),F); c,s=np.cos(lean),np.sin(lean)
        q=np.stack([q[...,0]*c-q[...,1]*s,q[...,0]*s+q[...,1]*c,q[...,2]],-1)
        o=ell(q,(0,9,0),(6.3,11,4.2)); i=ell(q,(.5,9.5,4.2),(3.9,8,3.6)); return smax(o,-i,1.2)*.85
    return f
def ear_in(cx,cz,lean):
    e=ear(cx,cz,lean)
    def f(p):
        q=p-np.array((cx,46,cz),F); c,s=np.cos(lean),np.sin(lean)
        q=np.stack([q[...,0]*c-q[...,1]*s,q[...,0]*s+q[...,1]*c,q[...,2]],-1)
        return ell(q,(.5,9.5,4.2),(4.4,8.5,4.1))
    return f
TILT=np.radians(16)
def hornq(p):
    q=p-np.array((70,33,1),F); c,s=np.cos(TILT),np.sin(TILT)
    return np.stack([q[...,0]*c-q[...,1]*s,q[...,0]*s+q[...,1]*c,q[...,2]],-1)
def horn(p): return cyl(hornq(p),(0,12.5,0),4.9,12.5,2.0)
def wick(p): return cap(hornq(p),(0,22,0),(0,31.5,0),1.15)
def crest(p): return smax(cap(p,(56,49,0),(60.5,59.5,0),4.6,.9),-1e3*np.ones(p.shape[:-1],F),.1)
def tail(p):
    d=smin(cap(p,(9,27,0),(4.6,24.5,0),1.9,1.5),cap(p,(4.6,24.5,0),(3.6,18,0),1.5,1.3),1); return smin(d,ell(p,(3.8,15.8,0),(2.1,3.4,2.1)),1.2)
SKIN,FAR,NAIL,EARIN,CYAN,WICK,TAIL=range(7)
#            albedo                 parlaklık  ışıma
MAT={SKIN:((.60,.67,.82),1.25,0),FAR:((.27,.32,.47),.8,0),NAIL:((.22,.29,.46),1.6,0),EARIN:((.20,.26,.44),.5,0),
     CYAN:((.02,.42,.60),1.9,.22),WICK:((.05,.60,.75),1.2,.5),TAIL:((.46,.53,.70),.9,0)}
NL,FL=[(14,7),(36,7)],[(22,-7.5),(43,-7.5)]
PARTS={
 'kuyruk':[(tail,TAIL)],
 'uzak':[(leg(*FL[0]),FAR),(nails(*FL[0]),NAIL)],
 'uzak2':[(leg(*FL[1]),FAR),(nails(*FL[1]),NAIL)],
 'govde':[(body,SKIN)],
 'yakin':[(leg(*NL[0]),SKIN),(nails(*NL[0]),NAIL)],
 'yakin2':[(leg(*NL[1]),SKIN),(nails(*NL[1]),NAIL)],
 'kafa':[(head,SKIN),(crest,CYAN),(ear(47,-7,.22),TAIL)],
 'kulak':[(ear(35,8,-.10),SKIN),(ear_in(35,8,-.10),EARIN)],
 'boynuz':[(horn,CYAN),(wick,WICK)],
}
OCC={'govde':['kafa','yakin','yakin2'],'yakin':[],'yakin2':[],'uzak':['govde','yakin','yakin2'],'uzak2':['govde','yakin2','kafa'],'kafa':['kulak','boynuz'],'boynuz':['kafa'],'kulak':['kafa'],'kuyruk':['govde']}
cy,sy,cp,sp=np.cos(YAW),np.sin(YAW),np.cos(PITCH),np.sin(PITCH)
R=np.array([[cy,0,sy],[-sp*-sy*-1*-1 if 0 else sp*sy,cp,-sp*cy],[-cp*sy,sp,cp*cy]],F) # satırlar: ekran sağ, yukarı, izleyici
PIV=np.array((44,30,0),F)
def toModel(s): return (s-PIV)@R+PIV     # ekran → model
def toScreen(m): return (np.asarray(m,F)-PIV)@R.T+PIV
def dist(parts,p):
    d=np.full(p.shape[:-1],1e3,F); m=np.zeros(p.shape[:-1],int)
    for f,k in parts:
        e=f(p).astype(F); m=np.where(e<d,k,m); d=np.minimum(d,e)
    return d,m
def env(r):
    """Stüdyo: üstte geniş ışık kutusu, solda dar şerit, sağda camgöbeği, altta mor yansıma"""
    x,y,z=r[...,0],r[...,1],r[...,2]
    s=lambda a,e0,e1:(lambda t:t*t*(3-2*t))(np.clip((a-e0)/(e1-e0),0,1))
    base=np.stack([.10+.16*s(y,-.3,1),.13+.19*s(y,-.3,1),.22+.24*s(y,-.3,1)],-1)
    top=s(y,.62,.80)*s(-np.abs(x+.18),-.62,-.42)*s(z,-.35,.05)
    strip=s(-np.abs(x+.80),-.13,-.05)*s(-np.abs(y-.15),-.55,-.35)*s(z,-.1,.2)
    cy_=s(x,.72,.95)*s(y,-.6,.1); vi=s(-y,.55,.95)
    return base+top[...,None]*np.array((2.3,2.35,2.45))+strip[...,None]*np.array((1.1,1.15,1.3))+cy_[...,None]*np.array((.08,.75,.95))+vi[...,None]*np.array((.26,.14,.55))
def render(name,ppu,ss=2):
    parts=PARTS[name]; n=ppu*ss; w,h=int(W*n),int(H*n)
    sx=(np.arange(w)+.5)/n+X0; syy=FEET-((np.arange(h)+.5)/n+Y0)
    gx,gy=np.meshgrid(sx,syy); o=np.stack([gx,gy,np.full_like(gx,45)],-1).reshape(-1,3).astype(F)
    d_=np.array((0,0,-1),F); t=np.zeros(len(o),F); act=np.arange(len(o)); hit=np.zeros(len(o),bool)
    for _ in range(90):
        p=toModel(o[act]+t[act,None]*d_); d,_m=dist(parts,p); t[act]+=np.maximum(d,.004)*.95
        ok=d<.012; hit[act[ok]]=True; act=act[(~ok)&(t[act]<95)]
        if not len(act): break
    ix=np.flatnonzero(hit); ps=o[ix]+t[ix,None]*d_; p=toModel(ps); _,m=dist(parts,p)
    e=.05; N=np.stack([dist(parts,p+e*np.eye(3,dtype=F)[k])[0]-dist(parts,p-e*np.eye(3,dtype=F)[k])[0] for k in range(3)],-1); N=norm(N)@R.T
    occ=parts+[q for o_ in OCC[name] for q in PARTS[o_]]
    ao=np.zeros(len(ix),F)
    for k,s in enumerate((1.2,3.,6.,10.)):
        dd=dist(occ,p+(N@R)*s)[0]; ao+=np.clip((s-dd)/s,0,1)*(.34,.28,.22,.16)[k]
    ao=np.clip(1-ao*.95,0,1)**1.25
    key=norm(np.array((-.42,.80,.55),F)); sh=np.ones(len(ix),F); tt=np.full(len(ix),1.2,F); lm=key@R
    for _ in range(22):
        dd=dist(occ,p+N@R*.25+lm*tt[:,None])[0]; sh=np.minimum(sh,np.clip(7*dd/tt,0,1)); tt+=np.clip(dd,.5,4)
    sh=.35+.65*sh
    alb=np.array([MAT[k][0] for k in range(7)],F)[m]; gl=np.array([MAT[k][1] for k in range(7)],F)[m]; em=np.array([MAT[k][2] for k in range(7)],F)[m]
    V=np.array((0,0,1),F); ndv=np.clip(N[:,2],0,1); ndl=np.clip(N@key,-1,1)
    wrap=np.clip((ndl+.35)/1.35,0,1)**1.9*sh
    sky=.5+.5*N[:,1]
    dif=wrap[:,None]*np.array((1.02,1.,.97))*.92+(ao*(.07+.24*sky))[:,None]*np.array((.72,.86,1.18))+(ao*np.clip(-N[:,1],0,1)*.16)[:,None]*np.array((.7,.5,1.3))
    fill=np.clip(N@norm(np.array((.9,.1,.35),F)),0,1)**2*ao*.30
    dif+=fill[:,None]*np.array((.25,.9,1.05))
    fr=(.075+.925*(1-ndv)**4.2)*gl
    Rf=2*ndv[:,None]*N-V; sp_=env(norm(Rf))*(fr+.05*gl)[:,None]*ao[:,None]**.6
    H_=norm(key+V); hi=np.clip(N@H_,0,1)
    spec=(hi**420*2.2+hi**60*.22)*gl*sh
    rim=(1-ndv)**3.2*np.clip(.35+N[:,0]*.9,0,1)*ao*.55
    col=alb*dif+sp_+spec[:,None]+rim[:,None]*np.array((.25,.85,1.))
    if em.max()>0:
        glass=alb*(.55+.9*(1-ndv)**1.5)[:,None]; q=hornq(p); core=np.exp(-(q[:,0]/3.2)**2) if name=='boynuz' else .4
        col+=em[:,None]*(glass*1.2+np.outer(core if np.ndim(core) else np.full(len(ix),core),(.25,.95,1.0))*.55)
    col=col*1.04; col=np.clip((col*(2.51*col+.03))/(col*(2.43*col+.59)+.14),0,1); col=col**(1/1.85)
    img=np.zeros((w*h,4),F); img[ix,:3]=col; img[ix,3]=1 if not name.startswith('yakin') else 1-np.clip((p[:,1]-11)/8,0,1)**1.5; img=img.reshape(h,w,4)
    a=img[...,3:]; pm=np.concatenate([img[...,:3]*a,a],-1).reshape(h//ss,ss,w//ss,ss,4).mean((1,3)); al=np.maximum(pm[...,3:],1e-4)
    return Image.fromarray((np.concatenate([pm[...,:3]/al,pm[...,3:]],-1).clip(0,1)*255+.5).astype(np.uint8))
def at(m): s=toScreen(m); return (round(float(s[0]),2),round(float(FEET-s[1]),2))
def job(a): render(a[0],a[1]).save(f'{a[2]}/{a[0]}.png')
if __name__=='__main__':
    import multiprocessing as M
    ppu=int(sys.argv[1]); out=sys.argv[2]; only=sys.argv[3].split(',') if len(sys.argv)>3 else list(PARTS)
    with M.Pool(3) as P: P.map(job,[(k,ppu,out) for k in only],1)
    print({n:at(m) for n,m in dict(goz=(54,37.5,14),burun=(74,28,9),agiz=(66,19,11),boynuzUc=(70+32.6*np.sin(TILT),33+32.6*np.cos(TILT),1),boynuzDip=(70,33,1),boyun=(34,26,0),kulak=(35,46,8),kuyruk=(9,27,0),nl1=(14,16,7),nl2=(36,16,7),fl1=(22,16,-7),fl2=(43,16,-7)).items()})
