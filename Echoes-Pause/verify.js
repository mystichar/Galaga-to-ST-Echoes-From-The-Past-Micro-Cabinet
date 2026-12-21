const fs=require('fs'),read=f=>fs.readFileSync(f),m=read('map.u16be'),t=read('tiles.4bpp'),p=read('pause_screen.idx');
if(p.length!==51840 || m.length!==1620 || t.length%32)throw Error("size");
for(let y=0;y<216;y++)for(let x=0;x<240;x++){
let id=m.readUInt16BE(2*((y>>3)*30+(x>>3)));
let at=id*32+4*(y%8)+((x%8)>>1);
if(at>=t.length||((t[at]>>(x%2?0:4))&15)!==p[y*240+x])throw Error("mismatch")
}
console.log('Verified 51840 pixels, '+t.length/32+' unique tiles.')
