const fs=require('fs'),z=require('zlib'),w=240,h=216,output='./';
fs.mkdirSync(output+'previews',{recursive:true});
const wr=(n,d)=>fs.writeFileSync(output+n,d);
const pal=['000000','000012','222','224','446','889','acf','ccf','c9f','86c','fa6','fca','ffb','c63','68e','fff'].map((s,i)=>i==1?[0,0,36]:Array.from(s.slice(0,3),c=>Math.round(Math.round(parseInt(c,16)*7/15)*255/7)));
pal[0]=[0,0,0];pal[1]=[0,0,36];pal[2]=[36,36,36];pal[3]=[36,36,73];pal[7]=[219,219,255];pal[12]=[255,219,109];pal[9]=[146,109,182];
const u=n=>{let b=Buffer.alloc(4);b.writeUInt32BE(n>>>0);return b};
function chunk(t,d){let b=Buffer.concat([Buffer.from(t),d]),v=-1;for(let c of b){v^=c;for(let i=8;i--;)v=(v>>>1)^((v&1)?0xedb88320:0)}return Buffer.concat([u(d.length),b,u(~v)])}
let pixels=Buffer.alloc(w*h);
function png(p=pixels,W=w,H=h){let dat=Buffer.alloc((W+1)*H);for(let y=0;y<H;y++)p.copy(dat,y*(W+1)+1,y*W,(y+1)*W);return Buffer.concat([Buffer.from('89504e470d0a1a0a','hex'),chunk('IHDR',Buffer.concat([u(W),u(H),Buffer.from([8,3,0,0,0])])),chunk('PLTE',Buffer.from(pal.flat())),chunk('IDAT',z.deflateSync(dat)),chunk('IEND',Buffer.alloc(0))])}
const font={};'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789+-/.'.split('').forEach((c,i)=>font[c]=[
'0e11111f111111','1e11111e11111e','0f10101010100f','1e11111111111e','1f10101e10101f','1f10101e101010','0f10101311110f','1111111f111111','0e04040404040e','0702020212120c','11121418141211','1010101010101f','111b1515111111','11191513111111','0e11111111110e','1e11111e101010','0e11111115120d','1e11111e141211','0f10100e01011e','1f040404040404','1111111111110e','11111111110a04','1111111515150a','11110a040a1111','11110a04040404','1f01020408101f','0e11131519110e','040c040404040e','0e11010204081f','1e01010e01011e','02060a121f0202','1f10101e01011e','0e10101e11110e','1f010204080808','0e11110e11110e','0e11110f01010e','0004041f040400','0000001f000000','01010204081010','00000000000c0c'][i]);
function px(x,y,c){if(x>=0&&x<w&&y>=0&&y<h)pixels[y*w+x]=c}
function box(x,y,W,H,c,r=0){for(let j=0;j<H;j++)for(let i=0;i<W;i++){let dx=Math.max(0,r-.5-Math.min(i,W-i-1)),dy=Math.max(0,r-.5-Math.min(j,H-j-1));if(dx*dx+dy*dy<=r*r)px(x+i,y+j,c)}}
function txt(x,y,t,c,step=6,bold=0){for(let ch of t){if(font[ch])Buffer.from(font[ch],'hex').forEach((n,j)=>{for(let k=0;k<5;k++)if(n&(16>>k))box(x+k,y+j,1+bold,1,c)});x+=step}}
function oval(x,y,rx,ry,c){for(let j=-ry;j<=ry;j++)for(let i=-rx;i<=rx;i++)if((i/rx)**2+(j/ry)**2<=1.04)px(x+i,y+j,c)}
function strip(x,y,widths,colors,ht=4){widths.forEach((v,i)=>{box(x,y,v,ht,colors[i]);x+=v+2})}
function badge(x,y,s,c){box(x,y,11,10,c,3);if(s=='II'){box(x+3,y+2,2,6,0);box(x+6,y+2,2,6,0)}else txt(x+3,y+1,s,0)}
function arrow(x,y,r,c){for(let j=0;j<7;j++)for(let i=-3;i<=3;i++)if((j<=3&&Math.abs(i)<=j)||(j>=4&&Math.abs(i)<=1))px(x+[i,3-j,-i,j-3][r],y+[j-3,i,3-j,-i][r],c)}
function delta(x,y){for(let j=0;j<19;j++){let a=Math.floor((j+1)*.46);for(let i=-a;i<=a;i++)if(j<12+Math.abs(i)*.8)px(x+i,y+j,i== -a?15:(i==a?13:12))}box(x,y+5,1,6,0);box(x-2,y+8,5,1,0)}
function key(x,y,R,c,d,s){oval(x,y+2,R+2,R+1,0);oval(x,y+2,R,R,d);oval(x,y,R,R,c);box(x-2,y-R+1,5,1,15);if(s)txt(x-2,y-3,s,0)}
// Original canvas crop. The action labels stay on the stock background tiles.
box(0,0,w,h,1);
for(let y of [0,16,144,160]){box(0,y,240,8,0);box(113,y,14,8,1)}
for(let [y,r] of [[0,0],[16,1],[144,3],[160,2]])arrow(3,y+3,r,6)
for(let [y,b,c] of [[0,'II',12],[16,'C',10],[144,'A',10],[160,'B',8]])badge(115,y==0?0:y-1,b,c)
box(72,176,160,8,0)
for(let [i,c] of [[0,10],[1,8],[2,10]]){let x=3+i*23;badge(x,175,'ABC'[i],c);if(i<2)txt(x+14,176,'+',7)}
// Main header
box(0,30,240,107,3,12);box(0,30,240,105,0,12)
box(4,32,232,10,8,5);box(76,31,88,12,0);box(178,32,2,10,0);box(180,32,24,10,10);box(204,32,2,10,0);box(206,32,30,10,6,5);box(205,32,2,10,0)
box(46,32,2,10,0);box(48,32,15,10,6);box(63,32,2,10,0)
box(85,33,3,8,12);box(90,33,3,8,12);txt(100,33,'PAUSED',12,9,1)
// Control deck and LCARS elbows
box(5,47,230,60,3,11);box(6,48,228,57,0,10)
box(10,51,219,50,8,10);box(10,70,219,11,0);box(10,72,219,7,10)
box(171,51,48,17,10);box(207,51,23,19,10,9)
box(17,56,205,40,0,6);box(77,49,87,15,0);box(65,92,110,12,0)
strip(72,97,[7,25,8,30,24],[9,8,10,6,10],4)
box(7,106,226,2,5);box(8,108,224,2,2)
// D-pad, black ball and metal shaft
oval(47,81,17,7,3);oval(47,81,14,5,5);oval(47,80,13,4,0);oval(47,80,6,2,2)
box(44,65,6,16,5);box(45,66,2,14,7);box(49,68,1,12,3)
oval(47,63,11,11,0);oval(47,62,10,10,5);oval(47,63,10,10,3);oval(48,64,9,9,2);oval(49,65,8,8,0);oval(44,59,4,3,5);oval(43,58,2,1,15)
arrow(47,48,0,6);arrow(47,92,2,6);arrow(25,74,3,6);arrow(69,74,1,6)
// HOME remains inactive, B and C are the two active small keys
key(92,54,6,5,3,'');box(89,53,7,2,2)
key(120,54,7,8,9,'B');key(148,54,7,10,13,'C')
delta(120,69)
for(let j=0;j<3;j++){box(80+j*4,74+j*4,26-j*4,2,[10,8,6][j]);box(134,74+j*4,26-j*4,2,[10,8,6][j])}
key(193,74,14,10,13,'');oval(193,74,11,11,12);oval(193,74,10,10,10);txt(190,71,'A',0,6,1)
// Recessed fascia
box(26,110,188,23,3,4);box(28,111,184,20,0,3)
strip(33,116,[7,19,4],[6,8,10],3);strip(33,122,[17,6,7],[10,9,6],3)
txt(74,117,'NCC-1701-D',7,7);txt(151,117,'START',12)
key(194,120,8,12,13,'');box(191,117,2,7,0);box(195,117,2,7,0)
box(0,190,240,26,0);box(1,192,238,20,6,10);box(10,192,220,20,0);box(20,191,200,22,0)
strip(12,192,[18,6,20],[6,10,8],5);strip(184,192,[12,7,23],[8,10,6],5)
strip(12,207,[7,12,25],[6,8,10],5);strip(184,207,[21,8,13],[10,8,6],5)
txt(61,199,'U.S.S. ENTERPRISE',11,7)
wr('pause_screen.png',png());wr('pause_screen.idx',pixels);
const flat=Buffer.from(pixels),rows=fs.readFileSync('layout.csv','utf8').trim().split(/\r?\n/).slice(1).map(l=>l.split(','));
const data=Buffer.alloc(256*224);for(let y=0;y<h;y++)flat.copy(data,(y+8)*256+8,w*y,w*y+w);
wr('plane_256x224.png',png(data,256,224));
for(let n of [...new Set(rows.map(row=>row[0]))]){
pixels=Buffer.from(flat);
for(let [i,name,id,ctl,t,idx,v,tx,ty,x,y,width] of rows.filter(row=>row[0]==n)){
if(t.length>width||+v!=2*(ty*32+Number(tx)))throw Error(t);
x-=8;y-=8;
for(let j=0;j<8;j++)if(flat.subarray((y+j)*240+x,(y+j)*240+x+width*8).some(Boolean))throw Error([n,id]);
txt(x+1,y,t,t=='NO FUNCTION'?5:15,8,1)
}
wr('previews/'+n.padStart(2,'0')+'.png',png())
}
wr('palette.cram',Buffer.from(pal.flatMap(([r,g,b])=>[Math.round(b/255*7)*2,Math.round(g/255*7)*32+Math.round(r/255*7)*2])))
let tiles=[],map=[];
for(let y=0;y<216;y+=8)for(let x=0;x<240;x+=8){let tile=[];for(let j=0;j<8;j++)for(let i=0;i<8;i+=2){let b=(y+j)*240+x+i;tile.push(flat[b]*16+flat[b+1])}let k=tile.join(',');if(!tiles.includes(k))tiles.push(k);map.push(tiles.indexOf(k))}
wr('tiles.4bpp',Buffer.from(tiles.flatMap(s=>s.split(',').map(Number))));wr('map.u16be',Buffer.from(map.flatMap(i=>[i>>8,i&255])));console.log(tiles.length,pal)
