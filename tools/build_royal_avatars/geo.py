import numpy as np
class M:
    def __init__(s): s.P=[];s.UV=[];s.I=[]
    def add(s,P,UV,I):
        o=len(s.P);s.P+=[tuple(p) for p in P];s.UV+=[tuple(u) for u in UV];s.I+=[tuple(i+o for i in t) for t in I]
    def arrays(s):
        P=np.array(s.P,np.float32);UV=np.array(s.UV,np.float32);I=np.array(s.I,np.uint32)
        N=np.zeros_like(P)
        a,b,c=P[I[:,0]],P[I[:,1]],P[I[:,2]]
        fn=np.cross(b-a,c-a)
        for k in range(3): np.add.at(N,I[:,k],fn)
        L=np.linalg.norm(N,axis=1,keepdims=True);N=N/np.maximum(L,1e-12)
        return P,N.astype(np.float32),UV,I
def grid(f,nu,nv,uv=None,closed_u=False,flip=False):
    """f(u,v)->xyz, u,v in [0,1]; uv(u,v)->(s,t)"""
    P=[];UV=[]
    for j in range(nv+1):
        for i in range(nu+1):
            u=i/nu;v=j/nv
            P.append(f(u,v));UV.append(uv(u,v) if uv else (u,v))
    I=[]
    for j in range(nv):
        for i in range(nu):
            a=j*(nu+1)+i;b=a+1;c=a+nu+1;d=c+1
            I+= [(a,c,b),(b,c,d)] if not flip else [(a,b,c),(b,d,c)]
    return P,UV,I
def tube(path,radius,nseg=10,uvscale=1.0,cap=True):
    """path: list of xyz; radius: float or list"""
    path=np.array(path,float);n=len(path)
    P=[];UV=[];I=[]
    for k in range(n):
        t=path[min(k+1,n-1)]-path[max(k-1,0)];t/=np.linalg.norm(t)+1e-12
        ref=np.array([0,0,1.0]) if abs(t[2])<0.9 else np.array([1.0,0,0])
        a=np.cross(t,ref);a/=np.linalg.norm(a);b=np.cross(t,a)
        r=radius[k] if hasattr(radius,'__len__') else radius
        for i in range(nseg+1):
            ang=2*np.pi*i/nseg
            P.append(path[k]+r*(np.cos(ang)*a+np.sin(ang)*b));UV.append((i/nseg,k/(n-1)*uvscale))
    for k in range(n-1):
        for i in range(nseg):
            a_=k*(nseg+1)+i;b_=a_+1;c_=a_+nseg+1;d_=c_+1
            I+=[(a_,b_,c_),(b_,d_,c_)]
    return P,UV,I
def ellipsoid(c,r,nu=20,nv=14,phi=(0,np.pi),th=(0,2*np.pi)):
    c=np.array(c);r=np.array(r)
    def f(u,v):
        p=phi[0]+(phi[1]-phi[0])*v;t=th[0]+(th[1]-th[0])*u
        return c+r*np.array([np.sin(p)*np.sin(t),np.cos(p),np.sin(p)*np.cos(t)])
    return grid(f,nu,nv,flip=True)
