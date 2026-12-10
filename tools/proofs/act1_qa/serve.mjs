// Static server for dist/ with long-lived process. Usage: node tools/proofs/act1_qa/serve.mjs <dir> <port>
import http from "node:http"; import fs from "node:fs"; import path from "node:path";
const root = path.resolve(process.argv[2]); const port = +process.argv[3];
const MIME = {".html":"text/html; charset=utf-8",".js":"application/javascript; charset=utf-8",".json":"application/json",".png":"image/png",".jpg":"image/jpeg",".webp":"image/webp",".hdr":"application/octet-stream",".glb":"model/gltf-binary",".wasm":"application/wasm",".mp3":"audio/mpeg",".wav":"audio/wav",".svg":"image/svg+xml",".ogg":"audio/ogg",".m4a":"audio/mp4"};
http.createServer((req,res)=>{ let rel=decodeURIComponent((req.url||"/").split("?")[0]); if(rel==="/")rel="/index.html"; const f=path.join(root,rel);
 if(!f.startsWith(root)||!fs.existsSync(f)||fs.statSync(f).isDirectory()){res.writeHead(404);res.end("nf");return;}
 res.writeHead(200,{"Content-Type":MIME[path.extname(f).toLowerCase()]||"application/octet-stream","Cache-Control":"no-store","Content-Length":fs.statSync(f).size}); fs.createReadStream(f).pipe(res);}).listen(port,"127.0.0.1",()=>console.log("serving",root,port));
