// Source pixels for the two rooms. No runtime canvas or external art needed.
// node scripts/rooms.mjs [path to WhimsyMods/public/assets]
import {writeFileSync} from 'node:fs'
import {execFileSync} from 'node:child_process'
import {join} from 'node:path'
import {crc32, deflateSync} from 'node:zlib'

function png(w,h,pixels) {
  function int(n){const b=Buffer.alloc(4);b.writeUInt32BE(n);return b}
  function chunk(t,data) {
    const body=Buffer.concat([Buffer.from(t),data])
    return Buffer.concat([int(data.length),body,int(crc32(body))])
  }
  const rgb=Buffer.alloc((w*3+1)*h)
  for(let i=0;i<pixels.length;i++) rgb.writeUIntBE(pixels[i],3*i+Math.floor(i/w)+1,3)
  return Buffer.concat([Buffer.from('89504e470d0a1a0a','hex'),
    chunk('IHDR',Buffer.concat([int(w),int(h),Buffer.from([8,2,0,0,0])])),
    chunk('IDAT',deflateSync(rgb,{level:9})),chunk('IEND',Buffer.alloc(0))])
}

function room(night,phone,workshop) {
  const left=phone?254:0, top=phone?-154:0, W=512-left, H=164-top
  const pixels=new Uint32Array(W*H)
  let seed=7553
  const rnd=n=>Math.floor((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296*n)
  const pair=(a,b)=>night?b:a
  const pal=(a,b)=>pair(a,b).split(' ').map(v=>parseInt(v,16))
  function rect(x,y,w,h,c) {
    const start=Math.max(x-left,0),end=Math.min(W,x-left+w)
    if(end<=start)return
    for(let j=Math.max(0,y-top)*W;j<Math.min(H,y+h-top)*W;j+=W)pixels.fill(c,j+start,j+end)
  }
  const dot=(x,y,c)=>rect(x,y,1,1,c)
  function line(x,y,u,v,c,s=1) {
    const n=Math.max(1,Math.abs(x-u),Math.abs(y-v))
    for(let i=0;i<=n;i++)rect(Math.round(x+(u-x)*i/n),Math.round(y+(v-y)*i/n),s,s,c)
  }
  function box(x,y,w,h,c,r=1) {
    rect(x,y+r,w,h-r*2,c)
    for(let i=0;i<r;i++) {
      rect(x+r-i,y+i,w-2*(r-i),1,c)
      rect(x+r-i,y+h-1-i,w-2*(r-i),1,c)
    }
  }
  function oval(x,y,a,b,c) {
    for(let j=-b;j<=b;j++){
      const dx=Math.round(a*Math.sqrt(1-j*j/((b+.25)**2)))
      rect(x-dx,y+j,dx*2+1,1,c)
    }
  }
  function sprite(x,y,rows,s=1) {
    rows.forEach((row,j)=>[...row].forEach((k,i)=>{
      if(k!=='.')rect(x+i*s,y+j*s,s,s,paints[k])
    }))
  }
  function mix(a,b,t) {
    let c=0
    for(let i=0;i<=16;i+=8)c|=(Math.round(((a>>i)&255)*(1-t)+((b>>i)&255)*t)<<i)
    return c
  }
  function glow(x,y,r,c,intensity) {
    for(let j=-r;j<=r;j++)for(let i=-r;i<=r;i++) {
      const k=1-Math.hypot(i,j)/r
      if(k<=0||x+i<left||x+i>=512||y+j<top||y+j>=164)continue
      const p=(y+j-top)*W+x+i-left
      pixels[p]=mix(pixels[p],c,Math.round(k*k*12)*intensity/12)
    }
  }
  const outline=pair(0x362b52,0x110f2d)
  const [deep,bark,oak,caramel,honey,straw]=pal('50314f 804251 b55f4d d78255 f9ac64 ffda8b','231936 4d2842 804059 b04f52 e58256 ffb165')
  const [ink,shade,steel,silver,cream,white]=pal('292847 5e5982 9296bc c6c7dc fff1d9 fffefa','191836 363562 655f92 9493c4 e9cbd6 fff2d8')
  const [pine,green,leaf,lime,mint]=pal('23525c 217a69 48a867 92d45d e0ed82','15314e 145062 297174 52b687 a6dd8f')
  const [violet,plum,grape,lilac,pink]=pal('482577 7340a4 9c6ae2 ca9bff f9d2ff','331e68 59349a 8459cd c48afa ffc6f9')
  const [red,rose,blush]=pal('ab3855 f56d77 ffadb0','a12e53 f25b6b ff9a8b')
  const light=0xfff7b2,amber=0xffb23f,blue=pair(0x397abb,0x3764a0),ice=pair(0x66d9e7,0x4ac3de)
  const paints={x:outline,d:deep,b:bark,o:oak,h:honey,t:straw,c:cream,w:white,i:ink,s:shade,a:steel,m:silver,v:violet,p:plum,g:grape,l:lilac,f:pink,r:red,R:rose,u:blush,G:green,L:leaf,M:lime,P:pine,Y:light,A:amber,B:blue,I:ice}
  const [wallA,wallB]=workshop?pal('e6d3f5 fde4cc','332554 473360'):pal('beddfa d8f3fd','182047 30386b')
  // A quiet expanse of wallpaper for the real headline. The phone scene
  // continues upward rather than shrinking the desk to fit under the type.
  for(let y=top;y<164;y++) {
    const t=Math.min(1,Math.max(0,(y-top)/(116-top)))
    rect(0,y,512,1,mix(wallA,wallB,Math.floor(18*t)/18))
  }
  for(let y=top+9,j=0;y<126;y+=20,j++) for(let x=6+(j%2)*12;x<512;x+=24) {
    const c=mix(pixels[(y-top)*W+Math.max(0,x-left)],night?0x96a4ff:0xffffff,night?.085:.3)
    rect(x-1,y,3,1,c);rect(x,y-1,1,3,c)
  }
  function plank(x,y,w,h) {
    rect(x,y,w,h,deep);rect(x+1,y+1,w-2,h-2,oak)
    rect(x+1,y+1,w-2,2,caramel);rect(x+2,y+1,w-4,1,honey)
    rect(x+1,y+h-2,w-2,1,bark)
    for(let i=0;i<w/12;i++)rect(x+1+rnd(w-11),y+3+rnd(Math.max(1,h-5)),3+rnd(8),1,rnd(2)?bark:caramel)
    for(const u of [x+3,x+w-5]){rect(u,y+3,2,2,deep);dot(u,y+3,honey)}
  }
  function column(x,y,h) {
    rect(x,y,14,h,deep);rect(x+1,y,12,h,bark);rect(x+2,y,8,h,oak)
    rect(x+2,y,2,h,caramel);rect(x+11,y,1,h,oak)
    for(let i=0;i<h/4;i++)rect(x+4+rnd(6),y+rnd(h),1,2+rnd(9),rnd(2)?bark:caramel)
  }
  function vine(x,y,length,side=1) {
    for(let i=0;i<length;i++){
      const a=x+Math.round(Math.sin(i/5)*2)
      rect(a,y+i,1,1,pine)
      if(i%5)continue
      const d=(i%10?-1:1)*side
      const col=rnd(2)?leaf:green
      for(let n=0;n<5;n++) {
        const w=[3,5,5,3,1][n]
        const xx=a+d*(n<2?3:4)-Math.floor(w/2)
        rect(xx,y+i+n,w,1,pine)
        if(n<3)rect(xx,y+i+n,w-1,1,n?col:lime)
      }
      if(i%15===0)dot(a+3*d,y+i+1,mint)
    }
  }
  function lights(x,y,end,dip) {
    const low=x0=>y+Math.round(dip*Math.sin(Math.PI*(x0-x)/(end-x)))
    for(let u=x;u<=end;u++)dot(u,low(u),night?shade:oak)
    for(let u=x+8;u<end;u+=18){
      const v=low(u)
      rect(u-1,v,3,3,bark);box(u-2,v+2,5,5,night?amber:honey)
      rect(u-1,v+2,3,4,light);dot(u-1,v+3,white)
      if(night)glow(u,v+4,12,amber,.44)
    }
  }
  function books(x,y,n) {
    const covers=[[blue,ice],[red,rose],[violet,grape],[pine,leaf],[oak,honey]]
    for(let i=0;i<n;i++) {
      const [c,d]=covers[(i+n)%5],w=4+rnd(4),h=15+rnd(11)
      rect(x,y-h,w,h,outline);rect(x+1,y-h+1,w-2,h-1,c)
      rect(x+1,y-h+1,1,h-1,d)
      rect(x+1,y-h+3,w-2,1,straw);rect(x+1,y-3,w-2,1,d)
      if(w>=6)rect(x+2,y-h+6,w-4,3,cream)
      x+=w
    }
  }
  function stack(x,y,n=3) {
    for(let i=0;i<n;i++) {
      const w=24+rnd(8),u=x+rnd(5),v=y-6*(i+1)
      box(u,v,w,6,outline);rect(u+1,v+1,w-2,4,[blue,red,leaf,plum][i])
      rect(u+4,v+2,w-5,2,cream);rect(u+7,v+3,7,1,silver)
    }
  }
  function pot(x,y) {
    box(x-7,y-11,15,11,outline);rect(x-6,y-9,13,8,oak)
    rect(x-6,y-8,9,6,caramel);rect(x-5,y-7,2,5,honey)
    box(x-9,y-13,19,5,deep);rect(x-8,y-12,17,3,oak);rect(x-8,y-12,13,2,honey)
    rect(x-7,y-13,15,1,bark)
  }
  function fern(x,y) {
    for(const [dx,dy] of [[-11,-9],[7,-14],[-4,-18],[11,-6],[-8,-3],[0,-11],[5,-5]]) {
      const u=x+dx,v=y-13+dy
      line(x,y-12,u,v,pine)
      oval(u,v,4,5,pine);oval(u,v-1,4,4,green)
      rect(u-3,v-3,5,3,leaf);rect(u-2,v-4,4,1,lime);dot(u-2,v-3,mint)
      line(u-1,v-1,u+1,v+2,leaf)
    }
    pot(x,y)
  }
  function star(x,y,c) {rect(x-2,y,5,1,c);rect(x,y-2,1,5,c);dot(x,y,white)}
  function windowView(x,y,w,h) {
    const bottom=y+h
    const [a,b,c]=pal('4799ee 91dbff fff2c2','111d53 5b50ae ff8999')
    for(let i=0;i<h;i++)rect(x,y+i,w,1,i<h*.45?mix(a,b,i/h*2.22):mix(b,c,(i/h-.45)*1.82))
    const sx=x+Math.round(w*.68),sy=y+19
    if(night) {
      for(let i=0;i<64;i++)dot(x+1+rnd(w-2),y+2+rnd(42),rnd(2)?lilac:white)
      for(let j=-9;j<=9;j++)for(let i=-9;i<=9;i++)if(i*i+j*j<=80&&(i+4)**2+(j+3)**2>65)dot(sx+i,sy+j,light)
      glow(sx,sy,22,straw,.23)
      star(x+14,y+12,white);star(x+36,y+23,straw)
    } else {
      oval(sx,sy,8,8,light);glow(sx,sy,23,0xfff9cf,.45)
      for(const [dx,dy] of [[15,15],[22,12],[25,18]])
        sprite(x+dx,y+dy,['B...B','.B.B.','..B..'])
    }
    for(const [u,v] of [[x+13,y+30],[x+w-16,y+23],[x+34,y+42]]) {
      const base=pair(0xc0e5ff,0x655baa), lit=pair(white,0x9285ce)
      for(const [dx,dy,r] of [[-9,0,7],[0,-4,8],[8,-1,6]]) {
        oval(u+dx,v+dy,r,r-3,base)
        oval(u+dx-1,v+dy-1,r-1,r-4,lit)
      }
      rect(u-17,v+1,36,2,base);rect(u-10,v+5,25,1,lit)
    }
    for(let u=0;u<w;u++){
      const v=y+49+Math.round(5*Math.sin(u*.15)+3*Math.sin(u*.31))
      rect(x+u,v,1,bottom-v,pair(0x829dd8,0x594883))
      rect(x+u,v+7+rnd(3),1,bottom-v-10,pair(0x5788bd,0x373463))
    }
    if(workshop){
      for(let u=0;u<w;u+=5) {
        const v=bottom-20-rnd(15),col=rnd(2)?green:pine
        for(let i=0;i<5;i++)rect(x+u-i,v+i*2,i*2+1,3,col)
        rect(x+u-2,v+10,6,bottom-v-10,col)
      }
      rect(x,bottom-18,w,18,leaf);rect(x,bottom-14,w,14,green)
    } else {
      for(let u=0;u<w;u+=12){
        const v=bottom-17-rnd(19),col=rnd(2)?pair(0x616898,0x25224b):pair(0x747bb3,0x312957)
        rect(x+u,v,12,bottom-v,col);rect(x+u,v,12,1,shade)
        rect(x+u+3,v-3,5,3,col);rect(x+u+5,v-7,1,5,col)
        for(let j=v+3;j<bottom-3;j+=5)for(let i=2;i<11;i+=4)
          if(rnd(3))rect(x+u+i,j,2,3,night?(rnd(2)?honey:light):silver)
      }
    }
    const frame=workshop?deep:shade,lit=workshop?caramel:cream
    for(const u of [x-5,x+Math.floor(w*.5),x+w]) {
      rect(u,y-5,6,h+9,frame);rect(u+1,y-4,3,h+7,lit);rect(u+1,y-4,1,h+7,workshop?honey:white)
    }
    for(const v of [y-5,y+Math.floor(h*.46),bottom]){
      rect(x-5,v,w+11,5,frame);rect(x-4,v+1,w+9,2,lit)
    }
    plank(x-10,bottom+3,w+21,7)
  }
  // Desk, shelves and window. Props share the same scale on both sites.
  if(workshop) {
    for(let y=0;y<130;y+=12)plank(280,y,240,12)
    column(270,0,135);column(494,0,134)
    windowView(296,19,78,88)
    plank(379,45,139,8);plank(379,102,139,7)
    column(0,0,127)
    vine(13,0,34)
  } else {
    windowView(279,13,114,89)
    // Curtain folds and tiebacks.
    for(const [u,dir] of [[271,1],[401,-1]])for(let i=0;i<105;i++){
      const ww=9+Math.round(14*(Math.abs(69-i)/69)**1.5)
      for(let j=0;j<ww;j++) {
        const strip=Math.floor(j*6/ww)
        dot(u+j*dir,i,[violet,plum,grape,lilac,grape,plum][strip])
      }
      if(i>=69&&i<74)rect(u-(dir<0?10:2),i,13,1,i===70?straw:oak)
    }
    // Pinboard and a little landscape print.
    rect(417,41,81,57,shade);rect(418,42,79,55,caramel);rect(420,44,75,51,bark)
    rect(421,45,73,49,oak)
    rect(431,52,22,27,cream);rect(433,54,18,19,ice)
    oval(446,59,3,3,light)
    for(let i=0;i<9;i++)rect(433+i,65+i,18-i,1,green)
    rect(440,51,3,3,red)
    for(const [u,v,col] of [[461,52,straw],[475,71,blush]]) {
      rect(u,v,14,14,col);rect(u+5,v-1,3,3,red)
      for(let i=0;i<3;i++)rect(u+2,v+5+i*2,7+rnd(4),1,oak)
    }
    plank(400,32,115,7)
    if(!phone)lights(3,-3,276,15)
    lights(400,-3,510,15)
    if(phone)plank(262,-4,148,8)
  }
  if(phone)lights(249,-160,516,17)
  else if(workshop)lights(11,-6,279,17)
  if(!phone)vine(workshop?18:6,-4,workshop?34:45)
  if(!night) {
    // Oblique bands of light reaching across the wall.
    for(let i=0;i<110;i++) {
      const x=270-i
      for(let j=0;j<64;j++){
        if(j>26&&j<32||x+j>=270||x+j<left)continue
        const k=(i+13-top)*W+x+j-left
        pixels[k]=mix(pixels[k],0xfff6cb,.14)
      }
    }
  }
  if(!phone) {
    // The desk drops below the text, extending the scene across the banner.
    plank(0,122,512,10)
  }
  rect(0,127,512,37,deep)
  for(let i=0;i<3;i++) {
    const y=128+i*8
    rect(0,y,512,7,caramel);rect(0,y,512,1,honey)
    for(let k=0;k<52;k++)rect(rnd(512),y+1+rnd(6),rnd(21)+2,1,rnd(2)?oak:honey)
    for(let x=38+(i%2)*63;x<510;x+=124)line(x,y,x-4,y+7,bark)
  }
  plank(0,151,512,10)
  rect(0,161,512,3,bark)
  if(!phone){stack(-4,144,3);fern(17,150)}
  const shadow=(x,y,r)=>oval(x,y,r,3,bark)
  function mug(x,y) {
    box(x+12,y-15,10,12,outline,2);box(x+15,y-13,5,8,silver);rect(x+15,y-12,4,5,oak)
    box(x,y-17,17,18,outline,2);box(x+1,y-16,15,16,steel)
    rect(x+1,y-14,12,12,silver);rect(x+1,y-13,10,11,cream)
    rect(x+1,y-16,15,2,white);rect(x+2,y-16,12,1,deep)
    sprite(x+4,y-12,['.RR.RR.','RuRRRRR','RRRRRRR','.RRRRR.','..RRR..','...R...'])
    for(let i=0;i<11;i++)rect(x+7+Math.round(2*Math.sin(i*.54)),y-20-i,2,1,cream)
  }
  function computer() {
    books(411,32,6);fern(474,32);vine(495,32,52);vine(483,33,20,-1)
    // Desktop speaker, floppy disks and a keyboard with lilac modifiers.
    shadow(436,134,21)
    box(421,94,25,40,outline,2);box(422,95,23,37,steel)
    rect(423,96,19,35,cream)
    for(const [y,r] of [[104,5],[121,8]]){
      oval(432,y,r,r,shade);oval(432,y,r-1,r-1,ink);oval(432,y,2,2,steel)
    }
    shadow(366,136,58)
    box(330,119,75,17,ink,2);rect(332,126,68,7,steel);rect(332,127,58,5,silver)
    // Bone-white CRT shell with bevels on its left and top edges.
    box(321,50,95,79,outline,4);box(322,51,93,76,shade,3)
    box(323,51,90,73,steel,2);box(322,51,84,76,silver,3)
    box(323,52,80,72,cream,2);rect(325,52,75,2,white);rect(323,55,2,63,white)
    rect(402,55,2,65,steel)
    for(let i=0;i<4;i++)rect(407,97+i*4,6,2,shade)
    box(328,57,70,55,steel,4);box(329,58,68,53,shade,4)
    box(331,60,65,50,ink,4);box(333,62,61,46,0x162344,3)
    rect(336,64,54,5,0x363b67)
    for(let i=0;i<3;i++)rect(338+i*4,66,2,2,[rose,straw,lime][i])
    rect(337,72,2,32,0x2c4065)
    const rows=[
      [[0,6,blush],[8,12,ice],[21,4,white]],
      [[3,6,lilac],[11,11,straw],[23,7,ice]],
      [[3,2,white]],[],
      [[0,5,blush],[7,9,ice],[18,3,white]],
      [[3,10,straw],[15,4,white],[21,8,mint]],
      [[0,2,white],[4,3,ice]]
    ]
    rows.forEach((chunks,i)=>chunks.forEach(([u,len,c])=>rect(342+u,73+i*4,len,2,c)))
    sprite(376,79,['..I.....I..','..II...II..','..IIIIIII..','.IIIIIIIII.','..IBIIIBI..','..IIIIIII..','...IIIII...'])
    rect(344,102,9,1,lime);rect(355,101,3,3,ice)
    rect(330,115,7,6,steel);rect(331,116,5,4,leaf);rect(332,116,3,2,mint)
    rect(370,116,25,4,shade);rect(371,117,23,2,ink)
    rect(388,121,6,2,steel)
    // A hand-written sticky on the screen frame.
    rect(393,102,11,12,honey);rect(393,102,11,10,light);rect(395,104,7,1,oak);rect(395,107,5,1,oak)
    for(let i=0;i<13;i++){
      const x=326-Math.floor(i/2)
      rect(x,136+i,82,1,outline)
      if(i>0&&i<11)rect(x+2,136+i,78,1,i<9?cream:steel)
    }
    for(let row=0;row<3;row++)for(let col=0;col<14;col++) {
      const x=329+col*5-row,y=137+row*3
      rect(x,y,4,3,shade);rect(x,y,4,2,!col||col===13?grape:silver)
      if(row===2&&col===4)rect(x,y,24,2,lilac)
    }
    line(405,129,423,131,ink);line(423,131,415,140,ink)
    oval(415,144,8,4,outline);oval(415,143,7,4,steel);oval(414,142,6,3,cream);rect(415,139,1,4,shade)
    shadow(469,135,20);stack(451,135,3);fern(464,117);mug(444,144)
    if(night)glow(359,93,56,0x50caff,.21)
  }
  function cat(x,y) {
    // Curled tail, sweater-soft stripes and front paws, facing the visitor.
    const edge=outline
    oval(x+4,y+2,34,4,bark)
    oval(x,y-2,31,5,edge);oval(x,y-3,30,4,rose);rect(x-24,y-4,48,2,blush)
    oval(x+6,y-14,20,13,edge);oval(x+6,y-14,19,12,grape);oval(x+5,y-16,19,10,lilac)
    for(let i=0;i<3;i++) {
      const u=x+5+i*6,v=y-26+i
      rect(u,v,3,5,grape);rect(u+1,v+4,2,2,grape)
    }
    for(let i=0;i<19;i++) {
      const u=x+25+Math.round(Math.sin(i/6)*5),v=y-15+i
      rect(u-3,v,8,3,edge);rect(u-2,v,6,2,i%7<3?grape:lilac)
    }
    box(x+19,y+2,12,7,edge,2);box(x+20,y+3,9,5,lilac);rect(x+20,y+4,4,3,cream)
    sprite(x-24,y-34,[
      '...xx..........xx...',
      '...xlx........xlx...',
      '...xfllxxxxxxllfx...',
      '...xlugllggllgulx...',
      '..xllullgllgllullx..',
      '..xlgllllllllllglx..',
      '.xllgllllllllllgllx.',
      '.xlggllccccccllgglx.',
      '.xllliicccccciilllx.',
      '.xllicciccccicccilx.',
      '.xluuucccrrcccuuulx.',
      '..xlcccciicicccclx..',
      '...xccccccccccccx...',
      '....xxccccccccxx....',
      '......xxxxxxxx......'
    ],2)
    rect(x-10,y-12,13,3,cream)
    rect(x-5,y-12,2,2,outline)
    rect(x-9,y-11,4,2,outline);rect(x-3,y-11,4,2,outline)
    for(const dx of [-19,0]){
      box(x+dx,y-9,11,8,edge,2);box(x+dx+1,y-8,9,6,cream)
      rect(x+dx+3,y-4,1,2,blush);rect(x+dx+6,y-4,1,2,blush)
    }
  }
  function bottle(x,y,s,glass,liquid,glint){
    const b=y-s*2
    box(x-4,b-6,9,9,outline);rect(x-3,b-5,7,7,glass)
    oval(x,y-s,s,s,outline);oval(x,y-s,s-1,s-1,glass)
    for(let j=-3;j<s-1;j++){
      const r=Math.max(0,Math.round(Math.sqrt((s-1)**2-j*j)))
      rect(x-r,y-s+j,2*r+1,1,j===-3?glint:j<s-4?liquid:mix(outline,liquid,.6))
    }
    rect(x-4,b-7,9,4,deep);rect(x-3,b-7,7,3,caramel);rect(x-3,b-7,4,1,straw)
    rect(x-s+2,b+s-2,2,5,white);dot(x-s+4,b+s-4,white)
    rect(x-1,y-s+1,2,2,glint);dot(x+3,y-s-1,glint)
  }
  function forge() {
    books(393,45,4)
    bottle(430,44,8,shade,ice,mint);bottle(447,44,6,silver,rose,light)
    fern(473,45);vine(487,43,33)
    // A hand-forged, two-faced pickaxe hanging on the tool rack.
    for(let i=0;i<3;i++)line(398,95-i,432,61-i,[deep,honey,bark][i],4)
    sprite(407,52,[
      '...xxxxxxx.......',
      '..xwwwwwwwxx.....',
      '.xmmmaaaawwwx....',
      'xmaaxxxxxmmwwx...',
      'xxxx.....xhammx..',
      '.........xAhamwx.',
      '..........xxhamx.',
      '............xamx.',
      '............xamwx',
      '.............xawx',
      '.............xamx',
      '..............xmx',
      '..............xx.'
    ],2)
    bottle(454,101,7,shade,leaf,lime)
    stack(460,102,3)
    // Hammer and anvil, cast in slate with cool polished edges.
    shadow(464,140,31)
    sprite(439,106,[
      '.......xxxxxxxxxxxxxxxxxxx..',
      '.......xwwwwwwwwwwwwwwwwwx..',
      'xxxxxxxxmmmmmmmmmmmmmmmmmx..',
      'xmaaaaaammmmmmmmmmmmmmmmxx..',
      '.xmaaaaaaaaasssssssssssxx...',
      '..xxssssssssssssssssssxx....',
      '....xxxxxxamasssssssxx......',
      '.........xamasssssssx.......',
      '.........xamasssssssx.......',
      '.........xamasssssssx.......',
      '........xammmasssssssxx.....',
      '.......xammmmmaaassssssx....',
      '......xxxxxxxxxxxxxxxxxxx...',
      '......xmmmmmmmmmmmmmmmmmx...',
      '.....xmaaaassssssssssssssx..',
      '.....xxxxxxxxxxxxxxxxxxxxx..'
    ],2)
    // A violet mushroom with a cream stem and tiny face, like the site mark.
    const mx=339
    shadow(mx,138,29)
    box(mx-20,114,41,23,deep,4);box(mx-18,115,37,20,oak,3)
    rect(mx-16,119,26,15,caramel);rect(mx-16,121,3,11,honey)
    rect(mx-22,113,45,8,deep);rect(mx-21,114,43,5,caramel);rect(mx-20,114,40,2,straw)
    for(let i=0;i<7;i++)rect(mx-18+6*i,124,3,3,bark)
    sprite(mx-5,122,['..AA...AA..','.AYYA.AYYA.','.AYYYYYYYA.','..AYYYYYA..','...AYYYA...','....AYA....','.....A.....'])
    box(mx-13,80,27,34,outline,5);box(mx-11,81,23,31,straw,4)
    box(mx-11,89,19,23,cream,4)
    rect(mx-6,98,3,6,ink);rect(mx+4,98,3,6,ink)
    rect(mx-9,104,4,2,blush);rect(mx+6,104,4,2,blush)
    for(let j=0;j<36;j++) {
      const r=Math.round(30*Math.sqrt(1-((j-29)/30)**2))
      const x=mx-r,y=54+j
      rect(x,y,r*2+1,1,outline)
      if(j<2||j>33)continue
      rect(x+2,y,r*2-3,1,plum)
      if(j<31)rect(x+2,y,Math.round(r*1.62),1,grape)
      if(j<22)rect(x+3,y,Math.round(r*1.08),1,lilac)
      if(j<13)rect(x+4,y,Math.round(r*.46),1,pink)
    }
    for(const [dx,dy,r] of [[-7,63,5],[12,69,5],[-19,76,4],[-1,80,3],[23,81,2]]) {
      oval(mx+dx,dy,r,r-1,pink);oval(mx+dx,dy-1,r-1,r-2,cream)
    }
    for(const [u,v,d] of [[318,107,-1],[361,103,1],[353,106,1],[323,100,-1]]) {
      line(u,v,u-5*d,112,pine,2)
      oval(u,v,5,4,green);oval(u-1,v-2,4,2,leaf);rect(u-2,v-4,4,1,lime)
    }
    shadow(386,139,24)
    bottle(384,138,13,shade,0x2cb1b9,0x95ffef)
    bottle(405,143,9,grape,plum,pink)
    bottle(296,137,10,silver,red,blush)
    stack(428,147,2)
    for(const [x,y] of [[368,61],[310,49],[380,90],[397,99],[307,100]])star(x,y,light)
    if(night){glow(339,77,42,0xd777ff,.27);glow(382,128,28,ice,.44)}
    vine(288,0,51);vine(297,0,31,-1)
  }
  function lantern(x,y) {
    rect(x,0,2,y,deep)
    rect(x-3,y,8,5,outline);rect(x-2,y+1,6,4,caramel)
    box(x-9,y+4,20,25,deep,2);rect(x-7,y+6,16,19,honey)
    rect(x-6,y+7,13,16,amber);rect(x-4,y+9,10,13,light)
    rect(x-2,y+12,5,9,white)
    rect(x-10,y+4,22,3,bark);rect(x-9,y+4,20,1,honey)
    rect(x-10,y+25,22,3,bark);rect(x-9,y+25,20,1,honey)
    rect(x-6,y+7,2,18,oak);rect(x+6,y+7,2,18,oak)
    if(night)glow(x,y+16,39,0xff9735,.52)
  }
  if(workshop){
    forge()
    if(!phone)lantern(254,16)
  }else{
    computer();cat(292,138)
    vine(267,0,37);vine(258,-2,22,-1)
    if(night)glow(305,63,52,0x5e80f1,.13)
  }
  if(phone&&workshop)lantern(488,9)
  return png(W,H,pixels)
}

for (const workshop of [false,true]) {
  const dest=workshop?process.argv[2]:join(import.meta.dirname,'../assets')
  if (!dest) continue
  for (const phone of [false,true]) for (const night of [false,true]) {
    const key=night?'night':'day'
    const image=room(night,phone,workshop)
    if (!workshop) {
      writeFileSync(join(dest,`studio-${phone?'phone':'wide'}-${key}.png`), image)
      continue
    }
    // The desktop publisher has a fixed asset list. Keep its original file
    // names and encode the new grid losslessly for the public templates.
    if (night && !phone) writeFileSync(join(dest,'meadow.png'),image)
    const file=join(dest,`cottage-${phone?'phone-':''}${key}.webp`)
    execFileSync('ffmpeg',['-hide_banner','-loglevel','error','-y','-i','pipe:0',
      '-frames:v','1','-c:v','libwebp','-lossless','1',file],{input:image,windowsHide:true})
  }
}
