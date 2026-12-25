(()=>{
 const canvas=document.createElement('canvas')
 canvas.id='silk'
 canvas.setAttribute('aria-hidden','true')
 document.body.prepend(canvas)
 const ctx=canvas.getContext('2d')
 if(!ctx)return
 const reduced=matchMedia('(prefers-reduced-motion:reduce)')
 let frame=0,last=-100,px=0,py=0,dx=0,dy=0
 const grain=document.createElement('canvas')
 grain.width=grain.height=150
 const noise=grain.getContext('2d'),data=noise.createImageData(150,150)
 for(let i=0;i<data.data.length;i+=4){
   data.data[i]=data.data[i+1]=data.data[i+2]=Math.random()*255
   data.data[i+3]=12
 }
 noise.putImageData(data,0,0)
 const texture=ctx.createPattern(grain,'repeat')
 function folds(t,flip){
  ctx.save()
  if(flip){ctx.translate(1600,1000);ctx.rotate(Math.PI)}
  ctx.translate(px*(flip?-45:55),py*38)
  const sin=Math.sin
  for(let j=0;j<4;j++){
   const s=t+j*.72
   const ax=880+150*sin(s),ay=85+78*sin(s+.6)-j*48
   const bx=1570+165*sin(s+2),by=36+128*sin(s*1.25)-j*55
   const edge=710+180*sin(s+.2)-j*68
   const path=new Path2D()
   path.moveTo(110,-360)
   path.bezierCurveTo(ax,ay,bx,by,1790,edge)
   path.lineTo(2030,-540);path.closePath()
   ctx.save()
   ctx.clip(path)
   const g=ctx.createLinearGradient(980+70*sin(s),350,1260,-180)
   ;[ [0,'#070709'],[.14,'#141418'],[.24,'#35363b'],[.33,'#a7a9b0'],[.37,'#e3e4e7'],[.44,'#68696e'],[.62,'#1d1e24'],[1,'#050508'] ].forEach(([k,c])=>g.addColorStop(k,c))
   ctx.globalAlpha=[.36,.87,.95,1][j]
   ctx.fillStyle=g;ctx.fillRect(-200,-200,2100,1450)
   ctx.restore()
   ctx.strokeStyle='rgba(255,255,255,.29)';ctx.lineWidth=1;ctx.stroke(path)
  }
  ctx.restore()
 }
 function draw(ms){
  if(!reduced.matches)frame=requestAnimationFrame(draw)
  if(ms-last<32&&!reduced.matches)return
  last=ms
  px+=(dx-px)*.07;py+=(dy-py)*.07
  const t=reduced.matches?0:ms*.00055
  ctx.setTransform(canvas.width/1600,0,0,canvas.height/1000,0,0)
  ctx.fillStyle='#070709';ctx.fillRect(0,0,1600,1000)
  folds(t,false);folds(t+.95,true)
  const haze=ctx.createRadialGradient(800,490,40,800,490,800)
  haze.addColorStop(0,'#09090be0');haze.addColorStop(.62,'#09090b55');haze.addColorStop(1,'#09090b11')
  ctx.fillStyle=haze;ctx.fillRect(0,0,1600,1000)
  ctx.resetTransform();ctx.fillStyle=texture;ctx.fillRect(0,0,canvas.width,canvas.height)
 }
 function start(){
  cancelAnimationFrame(frame)
  if(document.hidden)return
  const scale=Math.min(devicePixelRatio,1900/innerWidth,1500/innerHeight)
  canvas.width=innerWidth*scale;canvas.height=innerHeight*scale
  last=-100;draw(performance.now())
 }
 addEventListener('pointermove',e=>{dx=e.clientX/innerWidth-.5;dy=e.clientY/innerHeight-.5},{passive:true})
 addEventListener('resize',start)
 document.addEventListener('visibilitychange',start)
 reduced.addEventListener('change',start)
 start()
})()
