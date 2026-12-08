import {io,mul,apply} from './lib.mjs';
import fs from 'fs';
const out=new URL('./work/',import.meta.url).pathname;
for (const [f,tag] of [['female','queen'],['male','king']]) {
  const doc = await io.read(`../../frontend/public/avatars/${f}.glb`);
  const root = doc.getRoot(); const skin=root.listSkins()[0]; const joints=skin.listJoints(); const ibmA=skin.getInverseBindMatrices();
  const ibm=i=>{const m=[];ibmA.getElement(i,m);return m};
  const G=mul(joints[0].getWorldMatrix(),ibm(0));
  const jn=joints.map(j=>j.getName());
  const mesh=root.listNodes().find(n=>n.getMesh()).getMesh();
  const names=mesh.getExtras().targetNames;
  const prims=mesh.listPrimitives();
  const data={tag, prims:[]};
  const ARM=/(UpperArm|Forearm)$/, HAND=/(Hand|Finger)/;
  prims.forEach((p,pi)=>{
    const P=p.getAttribute('POSITION'),J=p.getAttribute('JOINTS_0'),W=p.getAttribute('WEIGHTS_0'),UV=p.getAttribute('TEXCOORD_0'),IDX=p.getIndices();
    const n=P.getCount(); const wp=[],dom=[],uv=[];
    for(let i=0;i<n;i++){wp.push(apply(G,P.getElement(i,[])));const j=J.getElement(i,[]),w=W.getElement(i,[]);let b=0;for(let c=1;c<4;c++)if(w[c]>w[b])b=c;dom.push(jn[j[b]]);uv.push(UV.getElement(i,[]));}
    const mat=p.getMaterial().getName();
    const rec={pi,mat,tris:[]};
    if(/_body$/.test(mat)){
      for(let t=0;t<IDX.getCount();t+=3){const a=IDX.getScalar(t),b=IDX.getScalar(t+1),c=IDX.getScalar(t+2);
        const ds=[dom[a],dom[b],dom[c]]; const cy=(wp[a][1]+wp[b][1]+wp[c][1])/3, cx=(wp[a][0]+wp[b][0]+wp[c][0])/3;
        let cls='linen';
        const hand=ds.filter(d=>HAND.test(d)).length>=2; const arm=ds.filter(d=>ARM.test(d)).length>=2; const neck=ds.filter(d=>/Neck$/.test(d)).length>=2;
        if(hand) cls='keep'; else if(neck || cy>1.43) cls='skin'; else cls='linen';   // galabeya: sleeves and body are cloth, only neck/hands are skin
        rec.tris.push([cls,uv[a],uv[b],uv[c]]);
      }
    }
    if(/_head$/.test(mat)){
      // eyelid vertices: nonzero eyeBlinkLeft/Right delta
      const lid={L:[],R:[]};
      p.listTargets().forEach((tg,ti)=>{ if(names[ti]!=='eyeBlinkLeft'&&names[ti]!=='eyeBlinkRight')return; const A=tg.getAttribute('POSITION'); if(!A)return;
        for(let i=0;i<A.getCount();i++){const d=A.getElement(i,[]); if(Math.hypot(...d)>2e-4){ lid[wp[i][0]>0?'L':'R'].push({uv:uv[i],w:wp[i],d:Math.hypot(...d)}); } } });
      rec.lid=lid;
    }
    data.prims.push(rec);
  });
  fs.writeFileSync(`${out}/${f}_prep.json`,JSON.stringify(data));
  const cc={};data.prims.forEach(r=>r.tris.forEach(t=>cc[t[0]]=(cc[t[0]]||0)+1));
  console.log(f,'tri classes',cc);
}
