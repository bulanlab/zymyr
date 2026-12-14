'use strict';
// Top-down view of the flight cage. It only reads what the editor already shows:
// the block chain (planned route) and the status JSON in #state (live position).
// It sends nothing to the drone.
(()=>{
 const CAGE={xmin:-1.5,xmax:1.5,ymin:-1.5,ymax:1.5,height:1.5};
 const words={
  ru:{title:'Клетка, вид сверху',idle:'Маршрут появится, когда вы соберёте блоки',out:'Точка за пределами клетки',height:'Высота',ground:'на земле',flying:'в полёте',start:'старт',m:'м'},
  kk:{title:'Тор, үстінен көрініс',idle:'Блоктарды жинағанда маршрут осында көрінеді',out:'Нүкте тордан тыс',height:'Биіктік',ground:'жерде',flying:'ұшып жүр',start:'старт',m:'м'},
  en:{title:'Cage, top view',idle:'Your route appears here as you build blocks',out:'Point is outside the cage',height:'Height',ground:'on the ground',flying:'flying',start:'start',m:'m'}};
 const ns='http://www.w3.org/2000/svg';
 const svg=document.getElementById('stageMap');
 const S=300, pad=18, scale=(S-2*pad)/(CAGE.xmax-CAGE.xmin);
 // Map frame: x forward (up on screen), y left (left on screen), ENU-style.
 const px=(x,y)=>[pad+(CAGE.ymax-y)*scale, pad+(CAGE.xmax-x)*scale];
 // Route points outside the cage are pinned to its wall so they stay visible (in red).
 const pin=v=>Math.min(S-pad,Math.max(pad,v));
 const pxc=(x,y)=>px(x,y).map(pin);
 const make=(tag,attrs,parent)=>{const e=document.createElementNS(ns,tag);for(const k in attrs)e.setAttribute(k,attrs[k]);(parent||svg).appendChild(e);return e;};
 const lang=()=>document.getElementById('language').value in words?document.getElementById('language').value:'ru';
 let route=[];let live=null;let layer;let flown=[];

 function grid(){
  make('rect',{x:pad,y:pad,width:S-2*pad,height:S-2*pad,rx:10,class:'cage'});
  for(let v=-1.2;v<=1.21;v+=.3){
   const [a]=px(0,v),[,b]=px(v,0);
   make('line',{x1:a,y1:pad,x2:a,y2:S-pad,class:Math.abs(v)<.01?'axis':'grid'});
   make('line',{x1:pad,y1:b,x2:S-pad,y2:b,class:Math.abs(v)<.01?'axis':'grid'});
  }
  const [ox,oy]=px(0,0);
  make('circle',{cx:ox,cy:oy,r:9,class:'home'});
  const [ax,ay]=px(1.38,0);make('path',{d:`M${ax} ${ay-6}l5 9h-10z`,class:'north'});
  const tx=make('text',{x:ax+9,y:ay+4,class:'axislabel'});tx.textContent='X';
  const [lx,ly]=px(0,1.38);const ty=make('text',{x:lx-4,y:ly-6,class:'axislabel'});ty.textContent='Y';
 }
 function chain(){
  if(typeof workspace==='undefined'||!workspace)return [];
  const tops=workspace.getTopBlocks(true);if(tops.length!==1)return [];
  const steps=[];let pos={x:0,y:0,z:0};let b=tops[0];
  while(b&&steps.length<100){
   const a=b.type.replace('zymyr_','');const n=f=>Number(b.getFieldValue(f));
   if(a==='takeoff')pos={x:pos.x,y:pos.y,z:n('z')};
   else if(a==='navigate')pos={x:n('x'),y:n('y'),z:n('z')};
   else if(a==='land')pos={x:pos.x,y:pos.y,z:0};
   steps.push({id:b.id,action:a,marker:a==='find_marker'?n('id'):null,...pos});
   b=b.getNextBlock();
  }
  return steps;
 }
 const inside=p=>p.x>=CAGE.xmin&&p.x<=CAGE.xmax&&p.y>=CAGE.ymin&&p.y<=CAGE.ymax&&p.z>=0&&p.z<=CAGE.height;
 function draw(){
  layer.replaceChildren();
  const w=words[lang()];
  document.getElementById('stageTitle').textContent=w.title;
  const active=document.getElementById('workspace').dataset.activeBlock;
  const ai=route.findIndex(s=>s.id===active);
  let prev={x:0,y:0};let bad=false;
  route.forEach((s,i)=>{
   if(s.x===prev.x&&s.y===prev.y){prev=s;return;}
   const [x1,y1]=pxc(prev.x,prev.y),[x2,y2]=pxc(s.x,s.y);
   const ok=inside(s);bad=bad||!ok;
   make('line',{x1,y1,x2,y2,class:'leg'+(ok?'':' bad')+(ai>=0&&i<ai?' done':'')+(i===ai?' now':'')},layer);
   prev=s;
  });
  if(flown.length>1)make('polyline',{points:flown.map(p=>pxc(p[0],p[1]).join(',')).join(' '),class:'flown'},layer);
  let n=0;
  route.forEach((s,i)=>{if(s.action!=='navigate')return;n++;const [x,y]=pxc(s.x,s.y);
   make('circle',{cx:x,cy:y,r:11,class:'stop'+(inside(s)?'':' bad')+(i===ai?' now':'')+(ai>i?' done':'')},layer);
   const t=make('text',{x,y:y+4,class:'stopnum'},layer);t.textContent=String(n);});
  if(live){const [x,y]=px(live.x,live.y);droneG.style.display='';droneG.setAttribute('class','drone'+(live.landed?'':' up'));droneG.style.transform=`translate(${x}px,${y}px) rotate(${-live.yaw*180/Math.PI}deg)`;}
  else droneG.style.display='none';
  const hint=document.getElementById('stageHint');
  hint.dataset.bad=String(bad);
  hint.textContent=bad?w.out:(route.length||document.body.classList.contains('python-mode')?'':w.idle);
  const z=live?Math.max(0,live.z):(ai>=0?route[ai].z:0);
  document.getElementById('heightFill').style.height=Math.min(100,z/CAGE.height*100)+'%';
  document.getElementById('heightValue').textContent=`${w.height} ${z.toFixed(2)} ${w.m}`+(live?` · ${live.landed?w.ground:w.flying}`:'');
 }
 grid();
 layer=make('g',{});
 const droneG=make('g',{class:'drone'});droneG.style.display='none';
 for(const [dx,dy] of [[-7,-7],[7,-7],[-7,7],[7,7]])make('circle',{cx:dx,cy:dy,r:5,class:'prop'},droneG);
 make('rect',{x:-5,y:-5,width:10,height:10,rx:3,class:'body'},droneG);
 make('path',{d:'M0 -13l4 6h-8z',class:'nose'},droneG);
 const sync=()=>{route=document.body.classList.contains('python-mode')?[]:chain();draw();};
 // The editor rebuilds the Blockly workspace when the language changes; follow it.
 let attached=null;
 setInterval(()=>{if(typeof workspace!=='undefined'&&workspace&&workspace!==attached){attached=workspace;workspace.addChangeListener(e=>{if(!e.isUiEvent)sync();});sync();}},200);
 new MutationObserver(()=>{
  try{const s=JSON.parse(document.getElementById('state').textContent);
   const p=s.position;const was=live;live=p&&s.position_valid!==false&&Number.isFinite(p.x)?{x:p.x,y:p.y,z:p.z,yaw:p.yaw||0,landed:!!s.landed}:null;
   // path actually flown: starts again at each takeoff
   if(live&&!live.landed){if(was&&was.landed)flown=[];const last=flown[flown.length-1];if(!last||Math.hypot(last[0]-live.x,last[1]-live.y)>.02)flown.push([live.x,live.y]);}}
  catch{live=null;}
  draw();
 }).observe(document.getElementById('state'),{childList:true,characterData:true,subtree:true});
 new MutationObserver(draw).observe(document.getElementById('workspace'),{attributes:true,attributeFilter:['data-active-block']});
 document.getElementById('language').addEventListener('change',()=>setTimeout(draw));
 document.addEventListener('zymyr-mode',()=>sync());
})();
