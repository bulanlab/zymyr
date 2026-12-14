'use strict';
const T={
 ru:{reasons:{LAND_REQUEST:'обычная посадка',USER_STOP:'остановлено кнопкой',BATTERY_LOW:'низкий заряд',LEASE_EXPIRED:'пропала связь с редактором',SESSION_CLOSED:'вкладка закрыта',CONTROL_LOST:'PX4 вышел из режима программы',TAKEN_OVER:'перехват пилотом',POSITION_INVALID:'потеряна позиция',STALE_TELEMETRY:'устаревшие данные',GEOFENCE_BREACH:'выход за клетку',SERVER_EXIT:'служба остановлена'},m:'м',tTitle:'Учитель',tokenLabel:'Ключ доступа',editorLink:'Редактор',nowTitle:'Сейчас',pilotNowLabel:'Летает',batteryLabel:'Батарея',heightLabel:'Высота',reasonLabel:'Остановка',stop:'Прервать и посадить',nextLabel:'Следующий пилот',progressTitle:'Успеваемость',csv:'Скачать CSV',logTitle:'Журнал попыток',rosterTitle:'Класс',rosterHint:'Один ученик на строку. Ученики выбирают себя в редакторе перед полётом.',passwordLabel:'Пароль учителя',saveRoster:'Сохранить список',limitsTitle:'Ограничения полёта',limitsHint:'Можно только уменьшить. Действует до перезапуска; менять после посадки.',limHeightLabel:'Высота, м',limSpeedLabel:'Скорость, м/с',saveLimits:'Применить',
  offline:'нет связи',online:'на связи',IDLE:'Готов, на земле',STARTING:'Взлёт',FLYING:'В полёте',LANDING:'Посадка',LANDED:'Приземлился',TAKEN_OVER:'Управление у пилота с пульта',all:'Все ученики',nobody:'—',noPilot:'— без имени —',empty:'Пока нет попыток. Они появятся после первого урока.',
  passed:'пройден',failed:'не пройден',incomplete:'не завершён',unassessable:'нельзя оценить',blocks:'блоки',python:'Python',time:'Время',who:'Ученик',lesson:'Урок',how:'Как',result:'Итог',details:'Подробности',saved:'Сохранено.',stopSent:'Запрос посадки отправлен.'},
 kk:{reasons:{LAND_REQUEST:'қалыпты қону',USER_STOP:'батырмамен тоқтатылды',BATTERY_LOW:'заряд төмен',LEASE_EXPIRED:'редактормен байланыс үзілді',SESSION_CLOSED:'бет жабылды',CONTROL_LOST:'PX4 бағдарлама режимінен шықты',TAKEN_OVER:'пилот басқаруды алды',POSITION_INVALID:'орын жоғалды',STALE_TELEMETRY:'деректер ескірді',GEOFENCE_BREACH:'тордан шығу',SERVER_EXIT:'қызмет тоқтатылды'},m:'м',tTitle:'Мұғалім',tokenLabel:'Қатынас кілті',editorLink:'Редактор',nowTitle:'Қазір',pilotNowLabel:'Ұшып жүр',batteryLabel:'Батарея',heightLabel:'Биіктік',reasonLabel:'Тоқтату',stop:'Тоқтату және қондыру',nextLabel:'Келесі пилот',progressTitle:'Үлгерім',csv:'CSV жүктеу',logTitle:'Әрекеттер журналы',rosterTitle:'Сынып',rosterHint:'Бір жолға бір оқушы. Оқушылар ұшар алдында редакторда өздерін таңдайды.',passwordLabel:'Мұғалім құпиясөзі',saveRoster:'Тізімді сақтау',limitsTitle:'Ұшу шектеулері',limitsHint:'Тек азайтуға болады. Қайта іске қосылғанға дейін әрекет етеді; қонғаннан кейін өзгертіңіз.',limHeightLabel:'Биіктік, м',limSpeedLabel:'Жылдамдық, м/с',saveLimits:'Қолдану',
  offline:'байланыс жоқ',online:'байланыста',IDLE:'Дайын, жерде',STARTING:'Көтерілу',FLYING:'Ұшып жүр',LANDING:'Қону',LANDED:'Қонды',TAKEN_OVER:'Басқару пульттегі пилотта',all:'Барлық оқушылар',nobody:'—',noPilot:'— атсыз —',empty:'Әзірге әрекет жоқ. Алғашқы сабақтан кейін пайда болады.',
  passed:'өтті',failed:'өтпеді',incomplete:'аяқталмады',unassessable:'бағалау мүмкін емес',blocks:'блоктар',python:'Python',time:'Уақыт',who:'Оқушы',lesson:'Сабақ',how:'Қалай',result:'Нәтиже',details:'Толығырақ',saved:'Сақталды.',stopSent:'Қону сұрауы жіберілді.'},
 en:{reasons:{LAND_REQUEST:'normal landing',USER_STOP:'stopped by button',BATTERY_LOW:'battery low',LEASE_EXPIRED:'editor connection lost',SESSION_CLOSED:'tab closed',CONTROL_LOST:'PX4 left program mode',TAKEN_OVER:'pilot took over',POSITION_INVALID:'position lost',STALE_TELEMETRY:'stale data',GEOFENCE_BREACH:'left the cage',SERVER_EXIT:'service stopped'},m:'m',tTitle:'Teacher',tokenLabel:'Access key',editorLink:'Editor',nowTitle:'Now',pilotNowLabel:'Flying',batteryLabel:'Battery',heightLabel:'Height',reasonLabel:'Stop reason',stop:'Abort and land',nextLabel:'Next pilot',progressTitle:'Progress',csv:'Download CSV',logTitle:'Attempt log',rosterTitle:'Class',rosterHint:'One student per line. Students pick their name in the editor before flying.',passwordLabel:'Teacher password',saveRoster:'Save list',limitsTitle:'Flight limits',limitsHint:'Can only be lowered. Lasts until restart; change after landing.',limHeightLabel:'Height, m',limSpeedLabel:'Speed, m/s',saveLimits:'Apply',
  offline:'offline',online:'online',IDLE:'Ready, on the ground',STARTING:'Taking off',FLYING:'Flying',LANDING:'Landing',LANDED:'Landed',TAKEN_OVER:'Pilot has the remote',all:'All students',nobody:'—',noPilot:'— no name —',empty:'No attempts yet. They appear after the first lesson.',
  passed:'passed',failed:'not passed',incomplete:'not finished',unassessable:'cannot assess',blocks:'blocks',python:'Python',time:'Time',who:'Student',lesson:'Lesson',how:'How',result:'Result',details:'Details',saved:'Saved.',stopSent:'Landing requested.'}};
const LESSONS={'01_first_takeoff':{ru:'1 · Взлёт',kk:'1 · Ұшу',en:'1 · Takeoff'},'02_square':{ru:'2 · Квадрат',kk:'2 · Шаршы',en:'2 · Square'},'03_find_marker':{ru:'3 · Метка',kk:'3 · Маркер',en:'3 · Marker'},
 '04_patrol':{ru:'4 · Патруль',kk:'4 · Күзет',en:'4 · Patrol'},'05_marker_tour':{ru:'5 · Обход меток',kk:'5 · Маркерлерді аралау',en:'5 · Marker tour'}};
const el=id=>document.getElementById(id);
const L=()=>T[el('language').value]?el('language').value:'ru';
const t=k=>T[L()][k]??k;
const lessonName=id=>(LESSONS[id]||{})[L()]||id;
let last={},rosterLoaded=false;
try{el('token').value=sessionStorage.getItem('zymyr-token')||'';}catch{}
async function api(action,data={}){
 const r=await fetch('/api',{method:'POST',headers:{'Content-Type':'application/json','Authorization':'Bearer '+el('token').value},body:JSON.stringify({action,...data}),signal:AbortSignal.timeout(3000)});
 const j=await r.json();if(!r.ok)throw new Error(j.code+': '+j.message);return j;}
function texts(){document.documentElement.lang=L();for(const id of ['tTitle','tokenLabel','editorLink','nowTitle','pilotNowLabel','batteryLabel','heightLabel','reasonLabel','stop','nextLabel','progressTitle','csv','logTitle','rosterTitle','rosterHint','passwordLabel','saveRoster','limitsTitle','limitsHint','limHeightLabel','limSpeedLabel','saveLimits'])el(id).textContent=t(id);draw();}
function cell(text,cls){const td=document.createElement('td');td.textContent=text;if(cls)td.className=cls;return td;}
function row(cells,head){const tr=document.createElement('tr');for(const c of cells){const x=head?document.createElement('th'):c;if(head)x.textContent=c;tr.appendChild(x);}return tr;}
function draw(){
 const s=last.status,c=last.cls;
 el('link').textContent=s?t('online'):t('offline');el('link').dataset.ok=String(!!s);
 if(s){el('nowState').textContent=t(s.state);el('nowState').dataset.state=s.state;
  el('battery').textContent=Math.round(s.battery*100)+' %';el('battery').dataset.low=String(s.battery<0.35);
  el('height').textContent=s.position_valid?s.position.z.toFixed(2)+' '+t('m'):'—';el('reason').textContent=s.reason?(T[L()].reasons[s.reason]||s.reason):t('nobody');}
 if(!c)return;
 el('pilotNow').textContent=c.flying||(s&&['STARTING','FLYING','LANDING'].includes(s.state)?t('noPilot'):t('nobody'));
 const sel=el('pilot'),cur=c.pilot||'';
 if(sel.dataset.names!==JSON.stringify(c.roster)){sel.dataset.names=JSON.stringify(c.roster);sel.replaceChildren(new Option(t('noPilot'),''),...c.roster.map(n=>new Option(n,n)));}
 if(document.activeElement!==sel)sel.value=cur;
 if(!rosterLoaded){el('rosterText').value=c.roster.join('\n');rosterLoaded=true;}
 // progress matrix
 const lessons=[...new Set([...Object.keys(LESSONS),...c.attempts.map(a=>a.lesson)])];
 const names=[...new Set([...c.roster,...Object.keys(c.progress)])];
 const tbl=el('progress');tbl.replaceChildren(row(['',...lessons.map(lessonName)],true));
 for(const n of names){const p=c.progress[n]||{};tbl.appendChild(row([cell(n,'name'),...lessons.map(id=>{const st=p[id];return cell(st==='passed'?'✓':st==='failed'?'✗':st?'·':'',st||'none');})]));}
 el('progressEmpty').textContent=c.attempts.length?'':t('empty');
 // filter + log
 const f=el('filter'),fv=f.value;
 f.replaceChildren(new Option(t('all'),''),...names.map(n=>new Option(n,n)));f.value=names.includes(fv)?fv:'';
 const log=el('attempts');log.replaceChildren(row([t('time'),t('who'),t('lesson'),t('how'),t('result'),t('details')],true));
 for(const a of c.attempts.slice().reverse().filter(a=>!f.value||a.pilot===f.value).slice(0,200))
  log.appendChild(row([cell(a.time),cell(a.pilot||t('noPilot')),cell(lessonName(a.lesson)),cell(t(a.kind)),cell(t(a.status),'st '+a.status),cell(a.message||'')]));
}
async function poll(){
 if(!el('token').value){last={};draw();return;}
 try{const [status,cls]=await Promise.all([api('status'),api('class_get')]);last={status,cls};}catch(e){last={};}
 draw();}
el('token').addEventListener('change',()=>{try{sessionStorage.setItem('zymyr-token',el('token').value);}catch{}rosterLoaded=false;poll();});
el('language').addEventListener('change',texts);
el('filter').addEventListener('change',draw);
el('pilot').addEventListener('change',async()=>{try{await api('class_pilot',{pilot:el('pilot').value||null});poll();}catch(e){el('message').textContent=e.message;}});
el('stop').onclick=async()=>{try{await api('stop');el('message').textContent=t('stopSent');}catch(e){el('message').textContent=e.message;}poll();};
el('saveRoster').onclick=async()=>{const roster=el('rosterText').value.split('\n').map(s=>s.trim()).filter(Boolean);
 try{await api('class_roster',{roster,password:el('password').value});el('message').textContent=t('saved');rosterLoaded=false;poll();}catch(e){el('message').textContent=e.message;}finally{el('password').value='';}};
el('saveLimits').onclick=async()=>{try{await api('teacher_limits',{password:el('password').value,limits:{height:Number(el('limHeight').value),speed:Number(el('limSpeed').value)}});el('message').textContent=t('saved');}catch(e){el('message').textContent=e.message;}finally{el('password').value='';}};
el('csv').onclick=()=>{const c=last.cls;if(!c)return;const q=v=>'"'+String(v??'').replace(/"/g,'""')+'"';
 const lines=[['time','student','lesson','how','result','details'].join(','),...c.attempts.map(a=>[a.time,a.pilot,a.lesson,a.kind,a.status,a.message].map(q).join(','))];
 const url=URL.createObjectURL(new Blob(['﻿'+lines.join('\n')],{type:'text/csv'}));const a=document.createElement('a');a.href=url;a.download='zymyr-class.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
texts();poll();setInterval(poll,1500);
