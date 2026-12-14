'use strict';
// First-visit guide through the editor. It only points at things; it never presses
// buttons or talks to the drone. Shown once per browser; the "?" button replays it.
(()=>{
 const S={
  ru:{next:'Дальше',back:'Назад',done:'Понятно',skip:'Пропустить',help:'Как пользоваться',steps:[
   ['#first','Выберите урок','Начните с «Первого взлёта». Каждый урок загружает готовую программу из блоков.'],
   ['.blocklyFlyout','Команды дрона','Перетащите блок отсюда в программу и прицепите снизу к другому блоку. Числа в блоках можно менять.'],
   ['#stageMap','Карта клетки','Здесь видно, куда полетит дрон. Точка за клеткой станет красной ещё до полёта.'],
   ['#run','Запуск','«Проверить» найдёт ошибки, «Запустить» отправит программу дрону. Во время полёта подсвечивается текущий блок.'],
   ['#stop','Красная кнопка','Всегда останавливает программу и сажает дрон. Если что-то пошло не так — жмите её.'],
   ['#modePython','Python','Когда освоитесь с блоками, переключитесь на Python: та же программа, но кодом.']]},
  kk:{next:'Әрі қарай',back:'Артқа',done:'Түсінікті',skip:'Өткізу',help:'Қалай қолдану',steps:[
   ['#first','Сабақты таңдаңыз','«Алғашқы ұшудан» бастаңыз. Әр сабақ блоктардан дайын бағдарламаны жүктейді.'],
   ['.blocklyFlyout','Дрон командалары','Блокты осы жерден бағдарламаға сүйреп, басқа блоктың астына жалғаңыз. Блоктағы сандарды өзгертуге болады.'],
   ['#stageMap','Тор картасы','Дрон қайда ұшатыны осында көрінеді. Тордан тыс нүкте ұшуға дейін қызыл болады.'],
   ['#run','Іске қосу','«Тексеру» қателерді табады, «Іске қосу» бағдарламаны дронға жібереді. Ұшу кезінде ағымдағы блок жанады.'],
   ['#stop','Қызыл батырма','Бағдарламаны әрқашан тоқтатып, дронды қондырады. Бірдеңе дұрыс болмаса — басыңыз.'],
   ['#modePython','Python','Блоктарды меңгергеннен кейін Python-ға ауысыңыз: сол бағдарлама, бірақ кодпен.']]},
  en:{next:'Next',back:'Back',done:'Got it',skip:'Skip',help:'How to use',steps:[
   ['#first','Pick a lesson','Start with "First takeoff". Each lesson loads a ready program made of blocks.'],
   ['.blocklyFlyout','Drone commands','Drag a block from here into the program and snap it under another block. Numbers in blocks can be changed.'],
   ['#stageMap','Cage map','Shows where the drone will fly. A point outside the cage turns red before the flight.'],
   ['#run','Run','"Check" finds mistakes, "Run" sends the program to the drone. The current block lights up in flight.'],
   ['#stop','Red button','Always stops the program and lands the drone. If anything goes wrong, press it.'],
   ['#modePython','Python','Once blocks feel easy, switch to Python: the same program, written as code.']]}};
 const el=id=>document.getElementById(id);
 const lang=()=>S[el('language').value]?el('language').value:'ru';
 const ring=document.createElement('div');ring.className='tour-ring';ring.hidden=true;
 const card=document.createElement('div');card.className='tour-card';card.hidden=true;card.setAttribute('role','dialog');card.setAttribute('aria-modal','false');
 document.body.append(ring,card);
 const help=document.createElement('button');help.className='tour-help';help.type='button';help.textContent='?';
 document.querySelector('.bar-end').appendChild(help);
 let i=0;
 function close(){ring.hidden=card.hidden=true;try{localStorage.setItem('zymyr-tour-done','1');}catch{}help.focus();}
 function show(){
  const w=S[lang()],steps=w.steps.filter(s=>{const t=document.querySelector(s[0]);return t&&t.getClientRects().length;});
  if(!steps.length)return close();
  i=Math.max(0,Math.min(i,steps.length-1));
  const [sel,title,text]=steps[i];const target=document.querySelector(sel);
  target.scrollIntoView({block:'nearest',inline:'nearest'});
  const r=target.getBoundingClientRect(),pad=6;
  Object.assign(ring.style,{left:r.left-pad+'px',top:r.top-pad+'px',width:r.width+2*pad+'px',height:r.height+2*pad+'px'});
  card.innerHTML='';
  const h=document.createElement('h3');h.textContent=title;
  const p=document.createElement('p');p.textContent=text;
  const dots=document.createElement('div');dots.className='tour-dots';dots.textContent=steps.map((_,k)=>k===i?'●':'○').join(' ');
  const row=document.createElement('div');row.className='tour-row';
  const skip=document.createElement('button');skip.textContent=w.skip;skip.className='tour-skip';skip.onclick=close;
  const back=document.createElement('button');back.textContent=w.back;back.disabled=i===0;back.onclick=()=>{i--;show();};
  const next=document.createElement('button');next.className='tour-next';next.textContent=i===steps.length-1?w.done:w.next;
  next.onclick=()=>{if(i===steps.length-1)close();else{i++;show();}};
  row.append(skip,back,next);card.append(h,p,dots,row);
  ring.hidden=card.hidden=false;
  // place the card beside the target, inside the window
  const cw=Math.min(340,innerWidth-24),ch=card.offsetHeight||180;
  let x=r.right+16,y=r.top;
  if(x+cw>innerWidth-12)x=r.left-cw-16;
  if(x<12){x=Math.min(Math.max(12,r.left),innerWidth-cw-12);y=r.bottom+16;if(y+ch>innerHeight-12)y=Math.max(12,r.top-ch-16);}
  y=Math.min(Math.max(12,y),innerHeight-ch-12);
  Object.assign(card.style,{left:x+'px',top:y+'px',width:cw+'px'});
  next.focus();
 }
 help.onclick=()=>{i=0;show();};
 function texts(){help.title=help.ariaLabel=S[lang()].help;if(!card.hidden)show();}
 el('language').addEventListener('change',()=>setTimeout(texts));
 addEventListener('resize',()=>{if(!card.hidden)show();});
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!card.hidden)close();});
 document.addEventListener('zymyr-mode',()=>{if(!card.hidden)show();});
 texts();
 let seen=false;try{seen=localStorage.getItem('zymyr-tour-done')==='1';}catch{}
 // Automated browser checks (navigator.webdriver) start without the guide.
 if(!seen&&!navigator.webdriver)setTimeout(()=>{i=0;show();},900);
})();
