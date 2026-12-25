const {chromium}=require('playwright');const fs=require('fs');
// cap.cjs scene frames(list|a-b) out w h
const [,,sc,fr,out,W=1920,H=1080]=process.argv;
(async()=>{const b=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});const p=await b.newPage({viewport:{width:+W,height:+H}});
p.on('pageerror',e=>console.log('ERR',e.message));await p.goto('http://localhost:4174/');await p.waitForTimeout(2500);
await p.evaluate(()=>{const el=[...document.querySelectorAll('button')].find(b=>/Kho cứu sóng/.test(b.textContent));el.click();document.body.classList.add('ui-hidden')});
await p.waitForTimeout(3500);
const G=JSON.parse(fs.readFileSync(__dirname+'/grid.json'));
console.log(await p.evaluate(({sc,G})=>{const A=window.__app;const s=A.sim();
 // dùng đúng bảng SINR của bản thuyết minh (lưới 1 m) cho cả hai bản đồ
 const fill=(g)=>g.map(r=>r.map((v,x)=>{if(v!=null)return v;for(let d=1;d<3;d++){if(r[x-d]!=null)return r[x-d];if(r[x+d]!=null)return r[x+d]}return 10}));
 const put=(arr,g0)=>{const g=fill(g0);for(let iy=0;iy<s.ny;iy++)for(let ix=0;ix<s.nx;ix++){const fx=Math.min(59,Math.max(0,(ix+.5)*60/s.nx-.5)),fy=Math.min(39,Math.max(0,(iy+.5)*40/s.ny-.5));const x0=Math.floor(fx),y0=Math.floor(fy),x1=Math.min(59,x0+1),y1=Math.min(39,y0+1),u=fx-x0,v=fy-y0;arr[iy*s.nx+ix]=(g[y0][x0]*(1-u)+g[y0][x1]*u)*(1-v)+(g[y1][x0]*(1-u)+g[y1][x1]*u)*v}};
 put(s.sinrBase,G.sinr_truoc);put(s.sinrRescue,G.sinr_sau);const o={keys:Object.keys(s)};
 const th=(a)=>{let n=0,l=0;for(let i=0;i<a.length;i++){const y=Math.floor(i/s.nx)*s.depth/s.ny;if(s.inRack[i]||y<5||y>33)continue;n++;if(a[i]<3)l++;}return l/n};
 if(s.sinrBase)o.base=th(s.sinrBase);if(s.sinrRescue)o.res=th(s.sinrRescue);
 A.layers.labels=false;A.layers.boresight=false;A.layers.beams=sc!=='s2';A.layers.walls=false;A.rebuildScene();A.agvMgr.rescueEngine.setConfig(sc==='s2'?{trackerLost:true}:{});A.setMetric(sc==='s2'?'sinr_base':'sinr_rescue');return JSON.stringify(o)},{sc,G}));
await p.waitForTimeout(1500);
const [a,z]=fr.includes('-')?fr.split('-').map(Number):[0,0];const L=fr.includes('-')?Array.from({length:z-a+1},(_,i)=>a+i):fr.split(',').map(Number);
fs.mkdirSync(out,{recursive:true});
await p.evaluate(({sc})=>{const st=document.createElement('style');st.textContent='body>*:not(#viewport):not(:has(#viewport)){visibility:hidden!important}';document.head.append(st);
 const sm=t=>{t=Math.min(1,Math.max(0,t));return t*t*(3-2*t)};const lp=(a,b,u)=>a.map((v,i)=>v+(b[i]-v)*u);
 // omni: vùng phủ mờ của ba trạm trần (minh họa): vòm mờ + vòng sóng lan ra
 const om=[];if(sc==='s2'){const T=window.__app.THREE,g=new T.Group();window.__app.scene.add(g);
  const fs=`varying vec3 p;uniform float t,o;void main(){float r=length(p.xz);float e=1.-smoothstep(6.,17.,r);float w=pow(.5+.5*sin((r-t*5.)*1.25),6.);float a=(.10+.42*w)*e*o;gl_FragColor=vec4(.86,1.,.93,a);}`;
  const vs=`varying vec3 p;void main(){p=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`;
  const fd=`varying vec3 p;varying float f;uniform float t,o;void main(){float r=length(p);float w=pow(.5+.5*sin((atan(p.y,length(p.xz)))*0.+(p.y+t*3.)*1.6),6.);gl_FragColor=vec4(.86,1.,.93,(.03+.20*pow(1.-f,2.2)+.05*w)*o);}`;
  const vd=`varying vec3 p;varying float f;void main(){p=position;vec4 m=modelViewMatrix*vec4(position,1.);f=abs(dot(normalize(normalMatrix*normal),normalize(-m.xyz)));gl_Position=projectionMatrix*m;}`;
  for(const x of [10,30,50]){const u={t:{value:0},o:{value:0}};
   const mk=(geo,v,f)=>{const m=new T.Mesh(geo,new T.ShaderMaterial({uniforms:u,vertexShader:v,fragmentShader:f,transparent:true,depthWrite:false,side:T.DoubleSide}));m.renderOrder=50;g.add(m);return m};
   const d=mk(new T.CircleGeometry(17,96).rotateX(-Math.PI/2),vs,fs);d.position.set(x,.14,20);
   const h=mk(new T.SphereGeometry(1,64,32,0,Math.PI*2,0,Math.PI/2).scale(13.5,9.6,13.5),vd,fd);h.position.set(x,.1,20);h.userData.dome=1;om.push(u)}}
 window.__pose=f=>{const t=f/24;const A=window.__app;om.forEach((u,i)=>{u.t.value=t;u.o.value=sm((t-.8-.45*i)/.8)*(1-.45*sm((t-5)/2.5))});
  if(sc==='s2'){const u=sm(t/9);A.cam(lp([-3,-17,25],[30,19.8,57],u),lp([24,15,1],[30,20,0],u));}
  else{const u=sm(t/20);A.cam(lp([62,-24,31],[24,-29,34],u),lp([37,14,0],[36,14,0],u));}}},{sc});
// phóng to trạm trần (bản vẽ gốc của app quá nhỏ khi nhìn cả kho) và ghi tọa độ màn hình để đặt nhãn
console.log(await p.evaluate(({K})=>{const A=window.__app,T=A.THREE,C=[];A.scene.traverse(o=>{if(/^antenna:/.test(o.name||'')&&Math.abs(o.position.z-20)<3)C.push(o)});C.sort((a,b)=>a.position.x-b.position.x);
 const m=new T.MeshBasicMaterial({color:0x7ee2a8});for(const c of C){c.scale.setScalar(K);const r=new T.Mesh(new T.TorusGeometry(.42,.05,12,48).rotateX(Math.PI/2),m);r.position.y=-.02;c.add(r)}
 window.__cells=()=>C.map(c=>{const v=c.position.clone().project(A.camera);return[+((v.x+1)/2).toFixed(4),+((1-v.y)/2).toFixed(4),+A.camera.position.distanceTo(c.position).toFixed(2)]});
 return C.map(c=>c.name+' '+c.position.toArray().map(v=>v.toFixed(1))+' '+c.children.map(k=>k.geometry?.type+JSON.stringify(k.geometry?.parameters)))},{K:+(process.env.K||3)}));
const TR={};
let cur=0;for(const f of L){const d=await p.evaluate(({f,cur,sc})=>{const A=window.__app;const w=sc==='s6'?240:0;const R=A.renderer,rr=R.render.bind(R);R.render=()=>{};for(let i=cur;i<=f+w;i++){window.__pose(Math.max(0,i-w));if(i===f+w)R.render=rr;A.step(1e5+i*1000/24);}return A.renderer.domElement.toDataURL('image/jpeg',.93)},{f,cur,sc});cur=f+(sc==='s6'?240:0)+1;TR[f+1]=await p.evaluate(()=>window.__cells());fs.writeFileSync(`${out}/${String(f+1).padStart(4,'0')}.jpg`,Buffer.from(d.split(',')[1],'base64'));}
if(L.length>1)fs.writeFileSync(out+'.json',JSON.stringify({f0:L[0]+1,pts:Object.fromEntries([0,1,2].map(i=>['c'+i,L.map(f=>TR[f+1][i])]))}));await b.close()})()
