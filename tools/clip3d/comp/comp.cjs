// comp.cjs FRAMES_DIR TRACK_DIR "a-b"|"f1,f2" out.mp4|outdir   (WORK=thư mục có tl.json)
const {chromium}=require('playwright'),fs=require('fs'),path=require('path'),http=require('http'),{spawn}=require('child_process');
const [,,FR,TR,R,OUT]=process.argv,W=process.env.WORK||'/home/user/out';
(async()=>{const srv=http.createServer((q,r)=>{const u=decodeURIComponent(q.url.split('?')[0]);const p=u.startsWith('/r/')?path.join(FR,u.slice(3)):path.join(__dirname,u);fs.readFile(p,(e,d)=>{if(e){r.writeHead(404);return r.end()}r.writeHead(200,{'content-type':p.endsWith('.html')?'text/html':p.endsWith('.js')?'text/javascript':p.endsWith('.jpg')?'image/jpeg':p.endsWith('.png')?'image/png':'font/otf','cache-control':'max-age=3600'});r.end(d)})}).listen(0);
const b=await chromium.launch(),p=await b.newPage({viewport:{width:1920,height:1080}});p.on('pageerror',e=>console.log('ERR',e.message));
await p.goto(`http://localhost:${srv.address().port}/comp.html`);const tl=JSON.parse(fs.readFileSync(W+'/tl.json'));const trk={};for(const f of fs.readdirSync(TR))trk[f.replace('.json','')]=JSON.parse(fs.readFileSync(path.join(TR,f)));
await p.evaluate(([a,b])=>init(a,b),[tl,trk]);
const vid=OUT.endsWith('.mp4');const L=R.includes('-')?(([a,z])=>Array.from({length:Math.min(z,Math.round(tl.total*24)-1)-a+1},(_,i)=>a+i))(R.split('-').map(Number)):R.split(',').map(Number);
let ff;if(vid)ff=spawn('ffmpeg',['-y','-v','error','-f','image2pipe','-c:v','mjpeg','-r','24','-i','-','-c:v','libx264','-preset','medium','-crf','18','-pix_fmt','yuv420p','-g','48','-r','24',OUT],{stdio:['pipe','inherit','inherit']});else fs.mkdirSync(OUT,{recursive:true});
for(const f of L){await p.evaluate(async f=>{await draw(f);await Promise.all([...document.querySelectorAll('#ov img')].map(i=>i.decode().catch(()=>0)))},f);const d=await p.screenshot({type:'jpeg',quality:93});if(vid){if(!ff.stdin.write(d))await new Promise(r=>ff.stdin.once('drain',r))}else fs.writeFileSync(`${OUT}/${String(f).padStart(5,'0')}.jpg`,d)}
if(vid){ff.stdin.end();await new Promise(r=>ff.on('close',r))}await b.close();srv.close()})();
