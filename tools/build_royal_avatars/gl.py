import json,struct,numpy as np
def load(path):
    b=open(path,'rb').read()
    l=struct.unpack('<I',b[12:16])[0]
    j=json.loads(b[20:20+l])
    off=20+l
    bl=struct.unpack('<I',b[off:off+4])[0]
    bin_=b[off+8:off+8+bl]
    return j,bin_
def quat_mat(q):
    x,y,z,w=q
    return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
def local(n):
    if 'matrix' in n: return np.array(n['matrix']).reshape(4,4).T
    M=np.eye(4)
    s=n.get('scale',[1,1,1]);r=n.get('rotation',[0,0,0,1]);t=n.get('translation',[0,0,0])
    M[:3,:3]=quat_mat(r)@np.diag(s);M[:3,3]=t
    return M
def worlds(j):
    N=len(j['nodes']);par={}
    for i,n in enumerate(j['nodes']):
        for c in n.get('children',[]): par[c]=i
    W={}
    def w(i):
        if i in W:return W[i]
        W[i]=(w(par[i])@local(j['nodes'][i])) if i in par else local(j['nodes'][i])
        return W[i]
    for i in range(N): w(i)
    return W,par
