'use strict';
const ui = {
 ru:{reset:'Сброс после посадки',panelLabel:'Панель',notice:'Редактор для локального стенда и симулятора. Полётная приёмка ещё не пройдена. Сворачивание вкладки прерывает миссию и запрашивает посадку.',tokenLabel:'Ключ доступа',first:'Первый взлёт',square:'Квадрат',check:'Проверить и показать Python',download:'Скачать Python',run:'Запустить миссию',stop:'Прервать и посадить',save:'Сохранить миссию',loadLabel:'Открыть миссию',stateLabel:'Состояние',takeoff:'Взлететь на %1 м',land:'Приземлиться',navigate:'Перейти X %1 Y %2 Z %3 м скорость %4 м/с',yaw:'Курс %1 рад',led:'Свет %1',colors:['красный','зелёный','синий','белый','выключен'],ready:'Команды проверены. Готовность дрона проверяется при запуске.',done:'Миссия завершена, посадка подтверждена.',stopping:'Посадка запрошена. Дождитесь подтверждения.',unknown:'Не удалось подтвердить команду. Проверьте состояние и пульт.',chain:'Соедините все блоки в одну цепочку.',edited:'Миссия изменена. Повторите проверку.',error:'Ошибка',limit:'Не более 100 команд.'},
 kk:{reset:'Қонғаннан кейін қалпына келтіру',panelLabel:'Панель',notice:'Жергілікті стенд пен симулятор редакторы. Ұшу сынағы әлі өткізілген жоқ. Қойынды жасырылғанда миссия тоқтап, қону сұралады.',tokenLabel:'Қатынас кілті',first:'Алғашқы ұшу',square:'Шаршы',check:'Тексеру және Python көрсету',download:'Python жүктеу',run:'Миссияны бастау',stop:'Тоқтату және қондыру',save:'Миссияны сақтау',loadLabel:'Миссияны ашу',stateLabel:'Күйі',takeoff:'%1 м биіктікке көтерілу',land:'Қону',navigate:'X %1 Y %2 Z %3 м нүктесіне өту жылдамдық %4 м/с',yaw:'Бағыт %1 рад',led:'Жарық %1',colors:['қызыл','жасыл','көк','ақ','сөндіру'],ready:'Пәрмендер тексерілді. Дрон дайындығы іске қосу кезінде тексеріледі.',done:'Миссия аяқталды, қону расталды.',stopping:'Қону сұралды. Растауды күтіңіз.',unknown:'Пәрмен расталмады. Күйді және пультті тексеріңіз.',chain:'Барлық блоктарды бір тізбекке қосыңыз.',edited:'Миссия өзгерді. Қайта тексеріңіз.',error:'Қате',limit:'100 пәрменнен аспауы керек.'},
 en:{reset:'Reset after landing',panelLabel:'Dashboard',notice:'Local bench and simulator editor. Flight acceptance is pending. Hiding this tab aborts the mission and requests landing.',tokenLabel:'Access token',first:'First takeoff',square:'Square',check:'Validate and show Python',download:'Download Python',run:'Run mission',stop:'Abort and land',save:'Save mission',loadLabel:'Open mission',stateLabel:'Status',takeoff:'Take off to %1 m',land:'Land',navigate:'Navigate X %1 Y %2 Z %3 m speed %4 m/s',yaw:'Yaw %1 rad',led:'LED %1',colors:['red','green','blue','white','off'],ready:'Commands validated. Aircraft readiness is checked at launch.',done:'Mission finished; landing confirmed.',stopping:'Landing requested. Wait for confirmation.',unknown:'Command unconfirmed. Check status and RC.',chain:'Connect all blocks into one sequence.',edited:'Mission changed. Validate again.',error:'Error',limit:'Use at most 100 commands.'}
};
const pyUi={
 ru:{pythonTitle:'Программа на Python',pythonHint:'Запускается на сервере в изолированном процессе с ограничениями времени, памяти и доступа. Доступны модули zymyr, math, time, random. Управление — только через Drone и проверки сервиса.',pythonFromBlocks:'Python из блоков',runPython:'Запустить Python',running:'Программа выполняется…',reasons:{COMPLETED:'Программа завершилась.',EXCEPTION:'Ошибка в программе',CPU_LIMIT:'Превышено процессорное время.',WALL_TIMEOUT:'Превышено время выполнения.',MEMORY_LIMIT:'Превышен лимит памяти.',STOPPED:'Программа остановлена.',KILLED:'Процесс программы завершён системой.',EXITED:'Процесс программы завершился без отчёта.'},line:'строка',truncated:'[вывод сокращён]',videoTitle:'Видео камеры',videoOn:'Показать видео',videoOff:'Скрыть видео',videoTest:'ТЕСТОВЫЙ ШАБЛОН, не камера.',videoStale:'Кадр устарел — видео не показывается.',videoUnavailable:'Видео недоступно.',latency:'задержка ≈ %1 мс (кадр %2 мс + запрос %3 мс), %4 к/с',ageUnknown:'время съёмки неизвестно'},
 kk:{pythonTitle:'Python бағдарламасы',pythonHint:'Серверде уақыт, жад және қатынас шектеулері бар оқшау процесте орындалады. zymyr, math, time, random модульдері қолжетімді. Басқару тек Drone және сервис тексерулері арқылы.',pythonFromBlocks:'Блоктардан Python',runPython:'Python іске қосу',running:'Бағдарлама орындалуда…',reasons:{COMPLETED:'Бағдарлама аяқталды.',EXCEPTION:'Бағдарламадағы қате',CPU_LIMIT:'Процессор уақыты асып кетті.',WALL_TIMEOUT:'Орындау уақыты асып кетті.',MEMORY_LIMIT:'Жад шегі асып кетті.',STOPPED:'Бағдарлама тоқтатылды.',KILLED:'Бағдарлама процесін жүйе тоқтатты.',EXITED:'Бағдарлама процесі есепсіз аяқталды.'},line:'жол',truncated:'[шығыс қысқартылды]',videoTitle:'Камера бейнесі',videoOn:'Бейнені көрсету',videoOff:'Бейнені жасыру',videoTest:'СЫНАҚ ҮЛГІСІ, камера емес.',videoStale:'Кадр ескірді — бейне көрсетілмейді.',videoUnavailable:'Бейне қолжетімсіз.',latency:'кідіріс ≈ %1 мс (кадр %2 мс + сұрау %3 мс), %4 кадр/с',ageUnknown:'түсіру уақыты белгісіз'},
 en:{pythonTitle:'Python program',pythonHint:'Runs on the server in an isolated process with time, memory and access limits. Modules: zymyr, math, time, random. Control only through Drone and the service checks.',pythonFromBlocks:'Python from blocks',runPython:'Run Python',running:'Program running…',reasons:{COMPLETED:'Program finished.',EXCEPTION:'Program error',CPU_LIMIT:'CPU time limit exceeded.',WALL_TIMEOUT:'Run time limit exceeded.',MEMORY_LIMIT:'Memory limit exceeded.',STOPPED:'Program stopped.',KILLED:'Program process was killed.',EXITED:'Program process exited without a report.'},line:'line',truncated:'[output truncated]',videoTitle:'Camera video',videoOn:'Show video',videoOff:'Hide video',videoTest:'TEST PATTERN, not a camera.',videoStale:'Frame is stale — video hidden.',videoUnavailable:'Video unavailable.',latency:'latency ≈ %1 ms (frame %2 ms + request %3 ms), %4 fps',ageUnknown:'capture time unknown'}
};
Object.assign(coachText.ru,{program_finished:'Программа завершилась. Посадку подтверждает состояние ниже; это не оценка задания.',PROGRAM_REJECTED:'Программа не прошла проверку до запуска. Исправь указанную строку: доступны только zymyr, math, time, random и без служебных имён с «__».',PROGRAM_BUSY:'Уже выполняется другая программа. Дождись её завершения или останови.',PROGRAM_DISABLED:'Запуск Python отключён преподавателем на этом сервере.',CPU_LIMIT:'Программа слишком долго считала. Проверь бесконечные циклы.',WALL_TIMEOUT:'Программа работала дольше разрешённого времени.',MEMORY_LIMIT:'Программа заняла слишком много памяти.'});
Object.assign(coachText.kk,{program_finished:'Бағдарлама аяқталды. Қонуды төмендегі күй растайды; бұл тапсырманы бағалау емес.',PROGRAM_REJECTED:'Бағдарлама іске қосу алдындағы тексеруден өтпеді. Көрсетілген жолды түзет: тек zymyr, math, time, random және «__» қызметтік атауларсыз.',PROGRAM_BUSY:'Басқа бағдарлама орындалып жатыр. Аяқталуын күт немесе тоқтат.',PROGRAM_DISABLED:'Бұл серверде Python іске қосуды оқытушы өшірген.',CPU_LIMIT:'Бағдарлама тым ұзақ есептеді. Шексіз циклдерді тексер.',WALL_TIMEOUT:'Бағдарлама рұқсат етілген уақыттан ұзақ жұмыс істеді.',MEMORY_LIMIT:'Бағдарлама тым көп жад алды.'});
Object.assign(coachText.en,{program_finished:'Program finished. Landing is confirmed by the status below; this is not a lesson assessment.',PROGRAM_REJECTED:'The program failed the pre-run check. Fix the reported line: only zymyr, math, time, random and no "__" names.',PROGRAM_BUSY:'Another program is running. Wait for it or stop it.',PROGRAM_DISABLED:'Python execution is disabled on this server.',CPU_LIMIT:'The program computed for too long. Look for endless loops.',WALL_TIMEOUT:'The program ran longer than allowed.',MEMORY_LIMIT:'The program used too much memory.'});
const el = id => document.getElementById(id);
let attemptReport=null, sourceMap=[], activeStep=null, runSource=null;
let programRun=null, blocksPython=null, videoOn=false, videoUrl=null;
let lang='ru', workspace, revision=0, python='', busy=false, session=null, aborted=false, heartbeat=null;
const sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));
const colorValues=['red','green','blue','white','off'];
const fields={takeoff:['z'],land:[],navigate:['x','y','z','speed'],find_marker:['id'],set_yaw:['yaw'],set_led:['color'],photo:[]};
function message(text){el('message').textContent=text;}
function markBlock(index){
 const source=sourceMap[index];
 if(!source||!workspace.getBlockById(source.block_id))return;
 workspace.highlightBlock(source.block_id);
 el('workspace').dataset.activeBlock=source.block_id;
}
function fail(error){if(Number.isInteger(error.workspaceStep))markBlock(error.workspaceStep);message(ui[lang].error+': '+error.message);coach(error.code||'unknown',coachState.step);}
async function api(action, payload={}){
 const response=await fetch('/api',{method:'POST',headers:{'Content-Type':'application/json','Authorization':'Bearer '+el('token').value},body:JSON.stringify({action,session,...payload}),signal:AbortSignal.timeout(3000)});
 const result=await response.json();
 if(!response.ok){const error=new Error(result.code+': '+result.message);error.code=result.code;error.stepIndex=result.step_index;error.line=result.line;throw error;}
 return result;
}
function defineBlocks(){
 const common={
 ru:{UNDO:'Отменить',REDO:'Повторить',DELETE_BLOCK:'Удалить блок',DELETE_X_BLOCKS:'Удалить %1 блоков',DUPLICATE_BLOCK:'Дублировать',ADD_COMMENT:'Добавить комментарий',REMOVE_COMMENT:'Удалить комментарий',HELP:'Справка',CLEAN_UP:'Упорядочить блоки',COLLAPSE_BLOCK:'Свернуть блок',EXPAND_BLOCK:'Развернуть блок',COLLAPSE_ALL:'Свернуть блоки',EXPAND_ALL:'Развернуть блоки',DISABLE_BLOCK:'Отключить блок',ENABLE_BLOCK:'Включить блок'},
 kk:{UNDO:'Болдырмау',REDO:'Қайталау',DELETE_BLOCK:'Блокты жою',DELETE_X_BLOCKS:'%1 блокты жою',DUPLICATE_BLOCK:'Көшірме жасау',ADD_COMMENT:'Түсініктеме қосу',REMOVE_COMMENT:'Түсініктемені жою',HELP:'Анықтама',CLEAN_UP:'Блоктарды реттеу',COLLAPSE_BLOCK:'Блокты жинау',EXPAND_BLOCK:'Блокты ашу',COLLAPSE_ALL:'Блоктарды жинау',EXPAND_ALL:'Блоктарды ашу',DISABLE_BLOCK:'Блокты өшіру',ENABLE_BLOCK:'Блокты қосу'},
 en:{UNDO:'Undo',REDO:'Redo',DELETE_BLOCK:'Delete block',DELETE_X_BLOCKS:'Delete %1 blocks',DUPLICATE_BLOCK:'Duplicate',ADD_COMMENT:'Add comment',REMOVE_COMMENT:'Remove comment',HELP:'Help',CLEAN_UP:'Clean up blocks',COLLAPSE_BLOCK:'Collapse block',EXPAND_BLOCK:'Expand block',COLLAPSE_ALL:'Collapse blocks',EXPAND_ALL:'Expand blocks',DISABLE_BLOCK:'Disable block',ENABLE_BLOCK:'Enable block'}
 };
 Blockly.setLocale(common[lang]);
 const numeric=(name,value)=>({type:'field_number',name:name,value:value});
 const specs=[
 ['takeoff',ui[lang].takeoff,[numeric('z',.8)]],
 ['land',ui[lang].land,[]],
 ['find_marker',{ru:'Проверить метку %1',kk:'%1 маркерін тексеру',en:'Observe marker %1'}[lang],[numeric('id',1)]],
 ['navigate',ui[lang].navigate,[numeric('x',0),numeric('y',0),numeric('z',.8),numeric('speed',.3)]],
 ['set_yaw',ui[lang].yaw,[numeric('yaw',0)]],
 ['set_led',ui[lang].led,[{type:'field_dropdown',name:'color',options:colorValues.map((v,i)=>[ui[lang].colors[i],v])}]],
 ['photo',{ru:'Сделать фото',kk:'Суретке түсіру',en:'Take photo'}[lang],[]]
 ];
 const blockColour={takeoff:'#0a8fa6',navigate:'#2f6fdb',set_yaw:'#6a58c9',set_led:'#c98a00',find_marker:'#178a5b',photo:'#b0479c',land:'#d23148'};
 for(const [action,label,args] of specs){
  Blockly.Blocks['zymyr_'+action]={init:function(){this.jsonInit({type:'zymyr_'+action,message0:label,args0:args,previousStatement:action==='takeoff'?undefined:null,nextStatement:action==='land'?undefined:null,colour:blockColour[action]});}};
 }
}
function stepsFromWorkspace(){
 const tops=workspace.getTopBlocks(true);
 if(tops.length!==1)throw new Error(ui[lang].chain);
 const result=[];sourceMap=[];let block=tops[0];
 while(block){
  if(result.length>=100)throw new Error(ui[lang].limit);
  const action=block.type.replace('zymyr_','');
  if(!fields[action] || !block.isEnabled())throw new Error(ui[lang].chain);
  const step={action};
  for(const name of fields[action])step[name]=name==='color'?block.getFieldValue(name):Number(block.getFieldValue(name));
  sourceMap.push({step_index:result.length,block_id:block.id,python_line:result.length+4});
  result.push(step);block=block.getNextBlock();
 }
 if(result.length!==workspace.getAllBlocks(false).length)throw new Error(ui[lang].chain);
 return result;
}
function loadSteps(steps){
 workspace.clear();let previous=null;
 for(const step of steps){
  const block=workspace.newBlock('zymyr_'+step.action);
  for(const name of fields[step.action])block.setFieldValue(String(step[name]),name);
  block.initSvg();block.render();
  if(previous)previous.nextConnection.connect(block.previousConnection);
  else block.moveBy(30,30);
  previous=block;
 }
 workspace.zoomToFit();
 const widest=workspace.getAllBlocks(false).sort((a,b)=>b.getHeightWidth().width-a.getHeightWidth().width)[0];
 if(widest)workspace.centerOnBlock(widest.id);
}
function initialise(steps){
 defineBlocks();
 workspace=Blockly.inject('workspace',{toolbox:{kind:'flyoutToolbox',contents:Object.keys(fields).map(action=>({kind:'block',type:'zymyr_'+action}))},grid:{spacing:28,length:3,colour:'#d7e6ed',snap:true},renderer:'zelos',media:'/vendor/blockly/media/',sounds:false,trashcan:false,maxBlocks:100,zoom:{controls:false,wheel:true,startScale:1,maxScale:1,minScale:.4}});
 workspace.addChangeListener(event=>{if(!event.isUiEvent){revision++;blocksPython=null;workspace.highlightBlock(null);delete el('workspace').dataset.activeBlock;python='';el('download').disabled=true;el('code').textContent=ui[lang].edited;coach('idle');el('lessonReport').textContent='';delete el('lessonReport').dataset.status;}});
 loadSteps(steps);
}
const first=[{action:'takeoff',z:.8},{action:'land'}];
const square=[{action:'takeoff',z:.8},...[[.6,0],[.6,.6],[0,.6],[0,0]].map(([x,y])=>({action:'navigate',x,y,z:.8,speed:.3})),{action:'land'}];
function translate(){el('markerTemplate').textContent={ru:'Найди метку',kk:'Маркерді тап',en:'Find marker'}[lang];el('attemptDownload').textContent={ru:'Скачать отчёт попытки',kk:'Әрекет есебін жүктеу',en:'Download attempt report'}[lang];for(const key of ['panelLabel','notice','tokenLabel','first','square','check','download','run','stop','save','loadLabel','stateLabel','tokenLabel','reset'])el(key).textContent=ui[lang][key];document.documentElement.lang=lang;for(const key of ['pythonTitle','pythonHint','pythonFromBlocks','runPython','videoTitle'])el(key).textContent=pyUi[lang][key];el('videoToggle').textContent=videoOn?pyUi[lang].videoOff:pyUi[lang].videoOn;coach(coachState.code,coachState.step);}
async function check(){
 const snapshot=revision;
 let result;
 try{result=await api('compile_mission',{steps:stepsFromWorkspace()});}
 catch(error){if(snapshot===revision)error.workspaceStep=error.stepIndex;throw error;}
 if(snapshot!==revision)throw new Error(ui[lang].edited);
 python=result.python;el('code').textContent=python;el('download').disabled=false;
 workspace.zoomToFit();
 const widest=workspace.getAllBlocks(false).sort((a,b)=>b.getHeightWidth().width-a.getHeightWidth().width)[0];
 if(widest)workspace.centerOnBlock(widest.id);
 message(ui[lang].ready);coach('checked');return result.steps;
}
function download(name,text,type){const url=URL.createObjectURL(new Blob([text],{type}));const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
function setBusy(value){busy=value;for(const id of ['run','check','first','square','load','language','token','save','reset','lesson','markerTemplate','runPython','pythonFromBlocks','pythonSource'])el(id).disabled=value;el('workspace').inert=value;}
async function showPhoto(photo){
 const response=await fetch('/photo/'+encodeURIComponent(photo.name),{headers:{'Authorization':'Bearer '+el('token').value},cache:'no-store',signal:AbortSignal.timeout(3000)});
 if(!response.ok)return;
 const image=el('photo');if(image.dataset.url)URL.revokeObjectURL(image.dataset.url);
 image.dataset.url=URL.createObjectURL(await response.blob());image.src=image.dataset.url;image.alt=photo.name;image.hidden=false;
 el('photoStatus').textContent=photo.name+(photo.position?` (${photo.position.x.toFixed(2)}, ${photo.position.y.toFixed(2)}, ${photo.position.z.toFixed(2)})`:'');
}
async function refresh(){const status=await api('status');el('state').textContent=JSON.stringify(status,null,2);return status;}
async function stop(){aborted=true;if(programRun){try{await api('program_stop',{run_id:programRun});}catch(error){}}try{await api('stop');message(ui[lang].stopping);coach('stop');await refresh();}catch(error){message(ui[lang].unknown+' '+error.message);coach('unknown');}}
async function run(){
 if(busy)return;activeStep=null;runSource=null;attemptReport=null;el('attemptDownload').disabled=true;el('lessonReport').textContent='';setBusy(true);aborted=false;let completed=false;let beatPending=false;
 try{
  const steps=await check();if(aborted)throw new Error(ui[lang].stopping);
  runSource={steps:steps.map(step=>({...step})),mapping:sourceMap.map(entry=>({...entry})),python};
  session=(await api('acquire')).session;
  if(aborted)throw new Error(ui[lang].stopping);
  heartbeat=setInterval(async()=>{if(beatPending||aborted)return;beatPending=true;try{await api('heartbeat');}catch(error){aborted=true;fail(error);}finally{beatPending=false;}},400);
  for(const [stepIndex,step] of steps.entries()){
   if(aborted)throw new Error(ui[lang].stopping);
   activeStep=stepIndex;markBlock(stepIndex);
   const {action,...arguments_}=step;
   if(action==='find_marker'){await api('marker',{marker_id:arguments_.id});coach('reached',stepIndex+1);continue;}
   if(action==='set_led'){await api('led',arguments_);continue;}
   if(action==='photo'){await showPhoto(await api('photo'));continue;}
   const command=await api('command',{name:action,arguments:arguments_,request_id:crypto.randomUUID()});
   coach('waiting',stepIndex+1);
   const deadline=Date.now()+60000;let seen=0;
   while(true){
    if(aborted)throw new Error(ui[lang].stopping);
    if(Date.now()-seen>400){seen=Date.now();refresh().catch(()=>{});}  // live position for the cage view
    if(Date.now()>deadline)throw new Error('TIMEOUT');
    const result=await api('result',{command_id:command.id});
    if(result.status==='failed'){const error=new Error(result.error);error.code=result.error;throw error;}
    if(result.status==='succeeded')break;
    await sleep(100);
   }
   coach('reached',stepIndex+1);
   await refresh();
  }
  activeStep=null;
  const status=await refresh();
  if(!status.telemetry_fresh||!status.landed||status.armed)throw new Error(ui[lang].unknown);
  completed=true;message(ui[lang].done);coach('finished');
  const assessment=await api('lesson_report',{lesson:el('lesson').value,language:lang});
  el('lessonReport').dataset.status=assessment.status;
  el('lessonReport').textContent=assessment.message+(assessment.reached===undefined?'':` (${assessment.reached}/${assessment.required})`);
 }catch(error){
  if(Number.isInteger(activeStep))error.workspaceStep=activeStep;
  fail(error);
  el('lessonReport').dataset.status='unassessable';
  el('lessonReport').textContent=coachText[lang].unknown;
  if(session){try{await api('stop');}catch(stopError){message(ui[lang].unknown+' '+stopError.message);}}
 }finally{
  clearInterval(heartbeat);heartbeat=null;
  if(session){
   try{attemptReport=await api('attempt_report',{lesson:el('lesson').value,language:lang});}catch(reportError){attemptReport={schema_version:1,lesson:el('lesson').value,assessment:{status:'unassessable'},evidence:null,note:'Server report unavailable; outcome unknown'};}
   attemptReport.client_source={...runSource,failed_step:completed?null:activeStep,trust:'Browser snapshot; not independently verified server evidence'};
   el('attemptDownload').disabled=false;
  }
  if(session){try{await api('release');}catch(error){if(completed)message(ui[lang].unknown+' '+error.message);coach('unknown');}}
  session=null;setBusy(false);
 }
}
el('lesson').onchange=()=>{el('lessonReport').textContent='';delete el('lessonReport').dataset.status;};
el('attemptDownload').onclick=()=>{if(attemptReport)download('zymyr_attempt.json',JSON.stringify(attemptReport,null,2),'application/json');};
el('markerTemplate').onclick=()=>{el('lesson').value='03_find_marker';loadSteps([{action:'takeoff',z:.8},{action:'navigate',x:.6,y:.6,z:.8,speed:.3},{action:'find_marker',id:1},{action:'land'}]);};
el('first').onclick=()=>{el('lesson').value='01_first_takeoff';loadSteps(first);};
el('square').onclick=()=>{el('lesson').value='02_square';loadSteps(square);};
el('check').onclick=()=>check().catch(fail);
el('download').onclick=()=>{if(python)download('zymyr_mission.py',python,'text/x-python');};
el('run').onclick=run;el('stop').onclick=stop;
el('reset').onclick=async()=>{try{await api('reset');await refresh();message('');}catch(error){fail(error);}};
el('save').onclick=()=>{try{download('zymyr_mission.json',JSON.stringify({version:1,steps:stepsFromWorkspace()},null,2),'application/json');}catch(error){fail(error);}};
el('load').onchange=async()=>{
 try{const file=el('load').files[0];if(!file)return;if(file.size>16000)throw new Error(ui[lang].limit);
 const data=JSON.parse(await file.text());if(data.version!==1)throw new Error('VERSION');
 const result=await api('compile_mission',{steps:data.steps});if(busy)return;loadSteps(result.steps);
 }catch(error){fail(error);}finally{el('load').value='';}
};
el('language').onchange=()=>{
 let steps;try{steps=stepsFromWorkspace();}catch(error){el('language').value=lang;fail(error);return;}
 lang=el('language').value;workspace.dispose();translate();initialise(steps);
};
document.addEventListener('visibilitychange',()=>{if(document.hidden&&busy)stop();if(document.hidden&&videoOn)toggleVideo();});
window.addEventListener('pagehide',()=>{
 if(programRun)fetch('/api',{method:'POST',keepalive:true,headers:{'Content-Type':'application/json','Authorization':'Bearer '+el('token').value},body:JSON.stringify({action:'program_stop',run_id:programRun})}).catch(()=>{});
 if(!session&&!programRun)return;
 aborted=true;
 fetch('/api',{method:'POST',keepalive:true,headers:{'Content-Type':'application/json','Authorization':'Bearer '+el('token').value},body:JSON.stringify({action:'stop'})}).catch(()=>{});
});
function showProgram(result){
 const text=pyUi[lang];const out=el('programOutput');
 let summary=result.state==='running'?text.running:(text.reasons[result.reason]||result.reason);
 if(result.error){summary+=': '+(result.error.code?result.error.code+' — ':'')+result.error.type+': '+result.error.message+(result.error.line?` (${text.line} ${result.error.line})`:'');}
 out.dataset.status=result.state;
 out.textContent=(result.output||'')+(result.truncated?'\n'+text.truncated:'')+'\n'+summary;
 return summary;
}
function markPythonLine(line){
 // Only map back to blocks when the program is exactly the Python generated from them.
 if(!line||el('pythonSource').value!==blocksPython)return;
 const index=sourceMap.findIndex(entry=>entry.python_line===line);
 if(index>=0)markBlock(index);
}
async function runPython(){
 if(busy)return;setBusy(true);aborted=false;el('lessonReport').textContent='';delete el('lessonReport').dataset.status;
 try{
  const started=await api('program_start',{source:el('pythonSource').value,lesson:el('lesson').value,language:lang});
  programRun=started.run_id;showProgram(started);coach('waiting');
  let result=started;
  while(result.state==='running'||result.state==='starting'){await sleep(300);result=await api('program_status',{run_id:programRun});showProgram(result);try{await refresh();}catch(error){}}
  const summary=showProgram(result);message(summary);
  if(result.error)markPythonLine(result.error.line);
  coach(result.reason==='COMPLETED'?'program_finished':result.reason==='STOPPED'?'stop':(result.error&&result.error.code)||result.reason||'unknown');
  if(result.assessment){el('lessonReport').dataset.status=result.assessment.status;el('lessonReport').textContent=result.assessment.message+(result.assessment.reached===undefined?'':` (${result.assessment.reached}/${result.assessment.required})`);}
 }catch(error){
  if(error.code==='PROGRAM_REJECTED'&&error.line)markPythonLine(error.line);
  fail(error);
 }finally{programRun=null;setBusy(false);try{await refresh();}catch(error){}}
}
async function toggleVideo(){
 videoOn=!videoOn;el('videoToggle').setAttribute('aria-pressed',String(videoOn));el('videoToggle').textContent=videoOn?pyUi[lang].videoOff:pyUi[lang].videoOn;
 if(!videoOn){el('video').hidden=true;el('videoStatus').textContent='';return;}
 const times=[];
 while(videoOn){
  const started=performance.now();
  try{
   const response=await fetch('/video/frame',{headers:{'Authorization':'Bearer '+el('token').value},cache:'no-store',signal:AbortSignal.timeout(2000)});
   if(!response.ok){
    const failure=await response.json().catch(()=>({}));
    el('video').hidden=true;  // never leave an old frame on screen
    el('videoStatus').textContent=failure.code==='VIDEO_STALE'?pyUi[lang].videoStale:pyUi[lang].videoUnavailable+(failure.code?' ('+failure.code+')':'');
   }else{
    const blob=await response.blob();const request=performance.now()-started;
    const age=Number(response.headers.get('X-Zymyr-Frame-Age-Ms'));const source=response.headers.get('X-Zymyr-Frame-Source')||'';
    const url=URL.createObjectURL(blob);el('video').src=url;el('video').hidden=false;if(videoUrl)URL.revokeObjectURL(videoUrl);videoUrl=url;
    times.push(performance.now());while(times.length>20)times.shift();
    const fps=times.length>1?(times.length-1)*1000/(times[times.length-1]-times[0]):0;
    const test=source==='test_pattern';el('videoStatus').dataset.test=String(test);
    el('videoStatus').textContent=(test?pyUi[lang].videoTest+' ':'')+pyUi[lang].latency.replace('%1',Math.round(age+request)).replace('%2',Math.round(age)).replace('%3',Math.round(request)).replace('%4',fps.toFixed(1))+(response.headers.get('X-Zymyr-Capture-Age-Known')==='0'?' · '+pyUi[lang].ageUnknown:'');
    el('video').dataset.frameSeq=response.headers.get('X-Zymyr-Frame-Seq');
   }
  }catch(error){el('video').hidden=true;el('videoStatus').textContent=pyUi[lang].videoUnavailable+' '+error.message;}
  await sleep(100);
 }
}
el('pythonFromBlocks').onclick=async()=>{try{await check();el('pythonSource').value=python;blocksPython=python;}catch(error){fail(error);}};
el('runPython').onclick=runPython;
el('videoToggle').onclick=toggleVideo;
translate();initialise(first);
el('pythonSource').value=python||'from zymyr import Drone\n\nwith Drone() as drone:\n    drone.takeoff(z=0.8)\n    drone.land()\n';
