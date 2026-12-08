import sys,asyncio,json
from playwright.async_api import async_playwright
JS="""
() => { const r=window.r; const m=r.model; const out={meshes:[],bones:{}};
 const V=new (m.position.constructor)();
 m.traverse(c=>{ if(c.isBone) {const p=c.getWorldPosition(V.clone()); out.bones[c.name]=[p.x,p.y,p.z];}});
 m.traverse(c=>{ if(!c.isMesh) return; const g=c.geometry; const n=g.attributes.position.count;
   const d=c.morphTargetDictionary||{}; const L=g.morphAttributes.position[d.eyeBlinkLeft], R=g.morphAttributes.position[d.eyeBlinkRight];
   const box=[1e9,1e9,1e9,-1e9,-1e9,-1e9]; const bl=[],br=[]; const uv=g.attributes.uv;
   for(let i=0;i<n;i++){ const p=c.getVertexPosition(i,V.clone()); c.localToWorld(p);
     for(let k=0;k<3;k++){const v=[p.x,p.y,p.z][k]; box[k]=Math.min(box[k],v); box[k+3]=Math.max(box[k+3],v);}
     const dl=Math.abs(L.getX(i))+Math.abs(L.getY(i))+Math.abs(L.getZ(i)); const dr=Math.abs(R.getX(i))+Math.abs(R.getY(i))+Math.abs(R.getZ(i));
     if(dl>1e-4) bl.push([uv.getX(i),uv.getY(i),p.x,p.y,p.z]); if(dr>1e-4) br.push([uv.getX(i),uv.getY(i),p.x,p.y,p.z]); }
   out.meshes.push({mat:c.material.name,n,box,bl,br,uvflip:null}); });
 out.verts=[]; m.traverse(c=>{ if(!c.isMesh||/opacity/.test(c.material.name)) return; const n=c.geometry.attributes.position.count; for(let i=0;i<n;i++){const p=c.getVertexPosition(i,V.clone()); c.localToWorld(p); if(p.y>1.05&&p.y<1.75) out.verts.push([p.x,p.y,p.z]);} });
 return out; }
"""
async def main(url,out):
    async with async_playwright() as p:
        b=await p.chromium.launch(args=["--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader"])
        pg=await b.new_page(viewport={'width':520,'height':640})
        await pg.goto('http://127.0.0.1:5173/harness.html')
        await pg.evaluate(f"load('{url}')"); await pg.wait_for_function("window.ready===true",timeout=60000)
        d=await pg.evaluate(JS); json.dump(d,open(out,'w')); await b.close()
asyncio.run(main(sys.argv[1],sys.argv[2]))
