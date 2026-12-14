'use strict';
// Python editor for older students: highlighting, line numbers, auto-indent,
// `drone.` completion, error line marking, an API reference and a full-width
// "Python" mode. Works on the existing #pythonSource textarea, so the editor
// logic in editor.js (run, stop, checks) is unchanged.
(()=>{
 const T={
  ru:{starter:'Заготовка урока',blocks:'Блоки',python:'Python',api:'Команды дрона',insert:'Вставить',errorAt:'Ошибка в строке',complete:'Tab — вставить, Esc — закрыть'},
  kk:{starter:'Сабақ дайындамасы',blocks:'Блоктар',python:'Python',api:'Дрон командалары',insert:'Қою',errorAt:'Қате жол',complete:'Tab — қою, Esc — жабу'},
  en:{starter:'Starter code',blocks:'Blocks',python:'Python',api:'Drone commands',insert:'Insert',errorAt:'Error on line',complete:'Tab to insert, Esc to close'}};
 // name, signature, snippet, description per language
 const API=[
  ['takeoff','takeoff(z)','takeoff(z=0.8)',{ru:'Взлететь на высоту z метров',kk:'z метр биіктікке көтерілу',en:'Take off to z metres'}],
  ['navigate','navigate(x, y, z, speed=0.5)','navigate(x=0.6, y=0.0, z=0.8, speed=0.3)',{ru:'Лететь в точку клетки (метры)',kk:'Тордағы нүктеге ұшу (метр)',en:'Fly to a point in the cage (metres)'}],
  ['navigate_relative','navigate_relative(dx=0, dy=0, dz=0, speed=0.5)','navigate_relative(dx=0.3, speed=0.3)',{ru:'Сместиться от текущего места',kk:'Қазіргі орыннан жылжу',en:'Move by an offset from here'}],
  ['set_yaw','set_yaw(yaw)','set_yaw(yaw=1.57)',{ru:'Повернуть нос (радианы)',kk:'Мұрынды бұру (радиан)',en:'Turn the nose (radians)'}],
  ['wait','wait(seconds)','wait(1.0)',{ru:'Зависнуть на месте (до 30 с)',kk:'Орнында тұру (30 с дейін)',en:'Hover in place (up to 30 s)'}],
  ['get_position','get_position()','get_position()',{ru:'Где я? x, y, z, yaw',kk:'Мен қайдамын? x, y, z, yaw',en:'Where am I? x, y, z, yaw'}],
  ['get_telemetry','get_telemetry()','get_telemetry()',{ru:'Позиция, батарея, в воздухе ли',kk:'Орын, батарея, ұшып жүр ме',en:'Position, battery, flying or not'}],
  ['find_marker','find_marker(id)','find_marker(1)',{ru:'Где метка id (ошибка, если не видна)',kk:'id маркері қайда (көрінбесе қате)',en:'Where marker id is (error if not seen)'}],
  ['wait_for_marker','wait_for_marker(id, timeout=5)','wait_for_marker(1, timeout=5)',{ru:'Ждать метку; None, если не нашлась',kk:'Маркерді күту; табылмаса None',en:'Wait for a marker; None if not found'}],
  ['set_led','set_led(color)',"set_led('green')",{ru:'Цвет подсветки',kk:'Жарық түсі',en:'LED colour'}],
  ['photo','photo()','photo()',{ru:'Сделать снимок камерой',kk:'Камерамен түсіру',en:'Take a camera photo'}],
  ['land','land()','land()',{ru:'Приземлиться',kk:'Қону',en:'Land'}],
  ['emergency_stop','emergency_stop()','emergency_stop()',{ru:'Срочно сесть',kk:'Шұғыл қону',en:'Land now'}]];
 // Starter programs for the Python lessons; tests/test_lessons_python.py keeps them equal to lessons/*/starter.py.
 const STARTERS={"04_patrol": "\"\"\"Lesson 04: patrol. Fly the square twice using a loop instead of copying commands.\"\"\"\nfrom zymyr import Drone\n\nCORNERS = [(0.6, 0.0), (0.6, -0.6), (0.0, -0.6), (0.0, 0.0)]\n\nwith Drone() as drone:\n    drone.takeoff(z=0.8)\n    for lap in range(2):\n        # TODO: visit every corner in CORNERS with drone.navigate(x, y, 0.8, speed=0.3)\n        print(\"lap\", lap + 1)\n    drone.land()\n", "05_marker_tour": "\"\"\"Lesson 05: marker tour. Visit markers 1 and 2, confirm each with the camera.\"\"\"\nfrom zymyr import Drone\n\nSTOPS = {1: (0.6, 0.6), 2: (-0.6, 0.6)}\n\nwith Drone() as drone:\n    drone.takeoff(z=0.8)\n    for marker_id, (x, y) in STOPS.items():\n        drone.navigate(x, y, 0.8, speed=0.3)\n        marker = drone.wait_for_marker(marker_id, timeout=5)\n        # TODO: if marker is None, turn the light red and stop the tour (break)\n        # TODO: otherwise fly to marker.x, marker.y and turn the light green\n    drone.navigate(0.0, 0.0, 0.8, speed=0.3)\n    drone.land()\n"};
 const el=id=>document.getElementById(id);
 const lang=()=>T[el('language').value]?el('language').value:'ru';
 const ta=el('pythonSource');
 const section=ta.closest('section');
 const home={parent:section.parentNode,next:section.nextSibling};

 // ---- editor chrome
 const box=document.createElement('div');box.className='codebox';
 const gutter=document.createElement('pre');gutter.className='gutter';gutter.setAttribute('aria-hidden','true');
 const hl=document.createElement('pre');hl.className='hl';hl.setAttribute('aria-hidden','true');
 ta.parentNode.insertBefore(box,ta);box.append(gutter,hl,ta);ta.setAttribute('wrap','off');
 const pop=document.createElement('ul');pop.className='complete';pop.setAttribute('role','listbox');pop.hidden=true;box.appendChild(pop);
 const status=document.createElement('p');status.className='codestatus';status.setAttribute('role','status');box.after(status);

 const KW=new Set('and as assert break class continue def del elif else except False finally for from global if import in is lambda None nonlocal not or pass raise return True try while with yield'.split(' '));
 const BI=new Set('print range len int float str abs min max round sum list dict tuple enumerate zip sorted isinstance'.split(' '));
 const esc=s=>s.replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
 function highlight(src){
  const re=/(#[^\n]*)|("""[\s\S]*?(?:"""|$)|'''[\s\S]*?(?:'''|$)|"(?:\\.|[^"\\\n])*"?|'(?:\\.|[^'\\\n])*'?)|(\b\d+(?:\.\d+)?\b)|([A-Za-z_][A-Za-z0-9_]*)|([^\w\s])/g;
  let out='',last=0,m,prevDot=false;
  while((m=re.exec(src))){
   out+=esc(src.slice(last,m.index));last=re.lastIndex;
   const [t,com,str,num,id,pun]=m;
   if(com)out+=`<i class="c">${esc(t)}</i>`;
   else if(str)out+=`<i class="s">${esc(t)}</i>`;
   else if(num)out+=`<i class="n">${t}</i>`;
   else if(id){
    if(KW.has(id))out+=`<i class="k">${id}</i>`;
    else if(prevDot&&API.some(a=>a[0]===id))out+=`<i class="m">${id}</i>`;
    else if(BI.has(id)||id==='Drone')out+=`<i class="b">${id}</i>`;
    else out+=id;
   } else out+=esc(t);
   prevDot=pun==='.';
  }
  return out+esc(src.slice(last))+'\n';
 }
 let errorLine=0;
 function render(){
  const v=ta.value;hl.innerHTML=highlight(v);
  const n=v.split('\n').length;let g='';
  for(let i=1;i<=n;i++)g+=(i===errorLine?'<b>'+i+'</b>':i)+'\n';
  gutter.innerHTML=g;
  box.style.setProperty('--err',errorLine?String(errorLine):'0');
  box.classList.toggle('has-error',!!errorLine);
  sync();
 }
 function sync(){hl.scrollTop=ta.scrollTop;hl.scrollLeft=ta.scrollLeft;gutter.scrollTop=ta.scrollTop;}
 // editor.js assigns .value directly (Python from blocks); re-render on that too.
 const desc=Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value');
 Object.defineProperty(ta,'value',{configurable:true,get(){return desc.get.call(this);},set(v){desc.set.call(this,v);errorLine=0;render();}});
 ta.addEventListener('input',()=>{errorLine=0;status.textContent='';render();suggest();});
 ta.addEventListener('scroll',sync);

 // ---- keys: indentation and completion
 function insert(text,selectBack=0){
  const s=ta.selectionStart,e=ta.selectionEnd;
  ta.setRangeText(text,s,e,'end');
  if(selectBack)ta.setSelectionRange(ta.selectionEnd-selectBack,ta.selectionEnd);
  ta.dispatchEvent(new Event('input'));
 }
 let items=[],sel=0;
 function word(){const before=ta.value.slice(0,ta.selectionStart);const m=/drone\.([A-Za-z_]*)$/.exec(before);return m?m[1]:null;}
 function suggest(){
  const w=word();
  items=w===null?[]:API.filter(a=>a[0].startsWith(w)&&a[0]!==w);
  if(!items.length){pop.hidden=true;return;}
  sel=0;draw();
  // place the popup under the caret line
  const line=ta.value.slice(0,ta.selectionStart).split('\n').length;
  const lh=parseFloat(getComputedStyle(ta).lineHeight)||20;
  pop.style.top=(12+line*lh-ta.scrollTop)+'px';
  pop.hidden=false;
 }
 function draw(){
  pop.replaceChildren(...items.map((a,i)=>{const li=document.createElement('li');li.setAttribute('role','option');li.setAttribute('aria-selected',String(i===sel));
   li.innerHTML=`<b>${a[1]}</b><span>${esc(a[3][lang()])}</span>`;
   li.onmousedown=ev=>{ev.preventDefault();sel=i;accept();};return li;}));
  const hint=document.createElement('li');hint.className='hint';hint.textContent=T[lang()].complete;pop.appendChild(hint);
 }
 function accept(){
  const a=items[sel];const w=word()||'';
  ta.setSelectionRange(ta.selectionStart-w.length,ta.selectionStart);
  pop.hidden=true;insert(a[2]);
 }
 ta.addEventListener('keydown',ev=>{
  if(!pop.hidden){
   if(ev.key==='ArrowDown'){ev.preventDefault();sel=(sel+1)%items.length;draw();return;}
   if(ev.key==='ArrowUp'){ev.preventDefault();sel=(sel+items.length-1)%items.length;draw();return;}
   if(ev.key==='Tab'||ev.key==='Enter'){ev.preventDefault();accept();return;}
   if(ev.key==='Escape'){ev.preventDefault();pop.hidden=true;return;}
  }
  if(ev.key==='Tab'&&!ev.shiftKey){ev.preventDefault();insert('    ');}
  else if(ev.key==='Enter'){
   const before=ta.value.slice(0,ta.selectionStart);const line=before.slice(before.lastIndexOf('\n')+1);
   let indent=/^\s*/.exec(line)[0];if(/:\s*(#.*)?$/.test(line))indent+='    ';
   ev.preventDefault();insert('\n'+indent);
  }
 });
 ta.addEventListener('blur',()=>{pop.hidden=true;});

 // ---- error line from the program result
 new MutationObserver(()=>{
  const out=el('programOutput');
  const m=out.dataset.status==='failed'&&/(?:line|строк\S*|жол\S*)\s+(\d+)/i.exec(out.textContent);
  errorLine=m?Number(m[1]):0;
  status.textContent=errorLine?`${T[lang()].errorAt} ${errorLine}`:'';
  render();
 }).observe(el('programOutput'),{attributes:true,childList:true,characterData:true,subtree:true});

 // ---- API reference
 const ref=document.createElement('div');ref.className='apiref';
 const refTitle=document.createElement('h3');const list=document.createElement('ul');ref.append(refTitle,list);
 section.appendChild(ref);
 function drawRef(){
  refTitle.textContent=T[lang()].api;
  list.replaceChildren(...API.map(a=>{const li=document.createElement('li');const b=document.createElement('button');b.type='button';
   b.innerHTML=`<code>drone.${a[1]}</code><span>${esc(a[3][lang()])}</span>`;b.title=T[lang()].insert;
   b.onclick=()=>{if(ta.disabled)return;ta.focus();const before=ta.value.slice(0,ta.selectionStart);const line=before.slice(before.lastIndexOf('\n')+1);
    const indent=line.trim()?'\n'+(/^\s*/.exec(line)[0]):'';insert(indent+'drone.'+a[2]);};
   li.appendChild(b);return li;}));
 }

 // ---- lesson starter for Python lessons
 const starterBtn=document.createElement('button');starterBtn.type='button';starterBtn.id='pythonStarter';
 el('pythonFromBlocks').before(starterBtn);
 function starterState(){starterBtn.hidden=!STARTERS[el('lesson').value];}
 starterBtn.onclick=()=>{const code=STARTERS[el('lesson').value];if(code&&!ta.disabled){ta.value=code;ta.focus();}};
 el('lesson').addEventListener('change',starterState);
 // ---- Blocks / Python mode
 const modes=document.createElement('div');modes.className='modes';modes.setAttribute('role','group');
 const mb=document.createElement('button');mb.id='modeBlocks';const mp=document.createElement('button');mp.id='modePython';
 modes.append(mb,mp);document.querySelector('.brand').after(modes);
 function setMode(python){
  document.body.classList.toggle('python-mode',python);
  mb.setAttribute('aria-pressed',String(!python));mp.setAttribute('aria-pressed',String(python));
  if(python){document.querySelector('.stage').insertBefore(section,document.querySelector('.files'));}
  else{home.parent.insertBefore(section,home.next);}
  try{localStorage.setItem('zymyr-mode',python?'python':'blocks');}catch{}
  if(!python&&typeof workspace!=='undefined'&&workspace)setTimeout(()=>Blockly.svgResize(workspace));
  document.dispatchEvent(new Event('zymyr-mode'));
  render();
 }
 mb.onclick=()=>setMode(false);mp.onclick=()=>setMode(true);
 function texts(){mb.textContent=T[lang()].blocks;mp.textContent=T[lang()].python;starterBtn.textContent=T[lang()].starter;starterState();drawRef();el('token').placeholder=el('tokenLabel').textContent;}
 el('language').addEventListener('change',()=>setTimeout(texts));
 texts();render();
 let saved='blocks';try{saved=localStorage.getItem('zymyr-mode')||'blocks';}catch{}
 setMode(saved==='python');
})();
