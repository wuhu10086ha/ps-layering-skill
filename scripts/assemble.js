const { writePsd } = require('ag-psd');
const fs = require('fs');
const m = JSON.parse(fs.readFileSync('manifest.json','utf8'));
function img(l){
  const buf = fs.readFileSync(l.file);
  return {width:l.width, height:l.height, data:new Uint8ClampedArray(buf.buffer, buf.byteOffset, buf.length)};
}
// 底部背景层(纯色, 被各组背景板覆盖)
const bgData = new Uint8ClampedArray(m.width*m.height*4);
for(let i=0;i<m.width*m.height;i++){ bgData[i*4]=243; bgData[i*4+1]=233; bgData[i*4+2]=220; bgData[i*4+3]=255; }
const children=[{name:'背景', imageData:{width:m.width,height:m.height,data:bgData}}];
for(const g of m.groups){
  const gl=[];
  for(const l of g.layers){
    const layer={name:l.name, left:l.left, top:l.top, imageData:img(l)};
    if(l.type==='text'){
      layer.text={
        text:l.text,
        transform:[1,0,0,1,(l.anchor_x!==undefined?l.anchor_x:l.x),l.baseline],
        style:{font:{name:l.font||'AdobeHeitiStd-Regular'}, fontSize:l.size,
               fillColor:{r:l.color[0],g:l.color[1],b:l.color[2]},
               fauxBold:(l.faux_bold!==undefined?!!l.faux_bold:!!l.bold),
               tracking: Math.round(l.tracking/l.size*1000)},
        paragraphStyle:{justification:l.align||'left'}
      };
    }
    gl.push(layer);
  }
  children.push({name:g.name, children:gl});
}
const compBuf=fs.readFileSync('final.raw');
if(m.final_raw_sha256){const h=require('crypto').createHash('sha256').update(compBuf).digest('hex');
  if(h!==m.final_raw_sha256) throw new Error('final.raw 与 manifest 不一致，请先重跑 build.py');}
const psd={width:m.width, height:m.height, children,
  imageData:{width:m.width,height:m.height,data:new Uint8ClampedArray(compBuf.buffer,compBuf.byteOffset,compBuf.length)}};
const buf=writePsd(psd);
fs.writeFileSync(process.env.OUT_PSD || 'out.psd', Buffer.from(buf));
console.log('psd written', buf.byteLength);
