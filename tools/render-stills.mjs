import path from 'path';
import {bundle} from '@remotion/bundler';
import {renderStill, selectComposition} from '@remotion/renderer';
import fs from 'fs';
const frames = JSON.parse(process.argv[2]); const outdir=process.argv[3]||'/tmp/stills';
fs.mkdirSync(outdir,{recursive:true});
const serve = await bundle({entryPoint:path.resolve('src/remotion/index.ts'), publicDir:path.resolve('public')});
const comp = await selectComposition({serveUrl:serve,id:'PaanBata',inputProps:{audio:false,captions:true}});
for (const f of frames){
  await renderStill({composition:comp,serveUrl:serve,frame:f,output:`${outdir}/f${String(f).padStart(6,'0')}.png`,inputProps:{audio:false,captions:true},scale:0.5});
  console.log('ok',f);
}
