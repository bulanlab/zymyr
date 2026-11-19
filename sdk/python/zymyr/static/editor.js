'use strict';
const ui = {
 ru:{reset:'Сброс после посадки',panelLabel:'Панель',notice:'Редактор для локального стенда и симулятора. Полётная приёмка ещё не пройдена. Сворачивание вкладки прерывает миссию и запрашивает посадку.',tokenLabel:'Ключ доступа',first:'Первый взлёт',square:'Квадрат',check:'Проверить и показать Python',download:'Скачать Python',run:'Запустить миссию',stop:'Прервать и посадить',save:'Сохранить миссию',loadLabel:'Открыть миссию',stateLabel:'Состояние',takeoff:'Взлететь на %1 м',land:'Приземлиться',navigate:'Перейти X %1 Y %2 Z %3 м скорость %4 м/с',yaw:'Курс %1 рад',led:'Свет %1',colors:['красный','зелёный','синий','белый','выключен'],ready:'Команды проверены. Готовность дрона проверяется при запуске.',done:'Миссия завершена, посадка подтверждена.',stopping:'Посадка запрошена. Дождитесь подтверждения.',unknown:'Не удалось подтвердить команду. Проверьте состояние и пульт.',chain:'Соедините все блоки в одну цепочку.',edited:'Миссия изменена. Повторите проверку.',error:'Ошибка',limit:'Не более 100 команд.'},
 kk:{reset:'Қонғаннан кейін қалпына келтіру',panelLabel:'Панель',notice:'Жергілікті стенд пен симулятор редакторы. Ұшу сынағы әлі өткізілген жоқ. Қойынды жасырылғанда миссия тоқтап, қону сұралады.',tokenLabel:'Қатынас кілті',first:'Алғашқы ұшу',square:'Шаршы',check:'Тексеру және Python көрсету',download:'Python жүктеу',run:'Миссияны бастау',stop:'Тоқтату және қондыру',save:'Миссияны сақтау',loadLabel:'Миссияны ашу',stateLabel:'Күйі',takeoff:'%1 м биіктікке көтерілу',land:'Қону',navigate:'X %1 Y %2 Z %3 м нүктесіне өту жылдамдық %4 м/с',yaw:'Бағыт %1 рад',led:'Жарық %1',colors:['қызыл','жасыл','көк','ақ','сөндіру'],ready:'Пәрмендер тексерілді. Дрон дайындығы іске қосу кезінде тексеріледі.',done:'Миссия аяқталды, қону расталды.',stopping:'Қону сұралды. Растауды күтіңіз.',unknown:'Пәрмен расталмады. Күйді және пультті тексеріңіз.',chain:'Барлық блоктарды бір тізбекке қосыңыз.',edited:'Миссия өзгерді. Қайта тексеріңіз.',error:'Қате',limit:'100 пәрменнен аспауы керек.'},
 en:{reset:'Reset after landing',panelLabel:'Dashboard',notice:'Local bench and simulator editor. Flight acceptance is pending. Hiding this tab aborts the mission and requests landing.',tokenLabel:'Access token',first:'First takeoff',square:'Square',check:'Validate and show Python',download:'Download Python',run:'Run mission',stop:'Abort and land',save:'Save mission',loadLabel:'Open mission',stateLabel:'Status',takeoff:'Take off to %1 m',land:'Land',navigate:'Navigate X %1 Y %2 Z %3 m speed %4 m/s',yaw:'Yaw %1 rad',led:'LED %1',colors:['red','green','blue','white','off'],ready:'Commands validated. Aircraft readiness is checked at launch.',done:'Mission finished; landing confirmed.',stopping:'Landing requested. Wait for confirmation.',unknown:'Command unconfirmed. Check status and RC.',chain:'Connect all blocks into one sequence.',edited:'Mission changed. Validate again.',error:'Error',limit:'Use at most 100 commands.'}
};
const el = id => document.getElementById(id);
let attemptReport=null, sourceMap=[], activeStep=null, runSource=null;
let lang='ru', workspace, revision=0, python='', busy=false, session=null, aborted=false, heartbeat=null;
const sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));
const colorValues=['red','green','blue','white','off'];
const fields={takeoff:['z'],land:[],navigate:['x','y','z','speed'],find_marker:['id'],set_yaw:['yaw'],set_led:['color']};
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
 if(!response.ok){const error=new Error(result.code+': '+result.message);error.code=result.code;error.stepIndex=result.step_index;throw error;}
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
 ['set_led',ui[lang].led,[{type:'field_dropdown',name:'color',options:colorValues.map((v,i)=>[ui[lang].colors[i],v])}]]
 ];
 for(const [action,label,args] of specs){
  Blockly.Blocks['zymyr_'+action]={init:function(){this.jsonInit({type:'zymyr_'+action,message0:label,args0:args,previousStatement:action==='takeoff'?undefined:null,nextStatement:action==='land'?undefined:null,colour:action==='land'?0:210});}};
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
 workspace=Blockly.inject('workspace',{toolbox:{kind:'categoryToolbox',contents:[{kind:'category',name:'ZYMYR',contents:Object.keys(fields).map(action=>({kind:'block',type:'zymyr_'+action}))}]},media:'/vendor/blockly/media/',sounds:false,trashcan:false,maxBlocks:100,zoom:{controls:false,wheel:true,startScale:1,maxScale:1,minScale:.4}});
 workspace.addChangeListener(event=>{if(!event.isUiEvent){revision++;workspace.highlightBlock(null);delete el('workspace').dataset.activeBlock;python='';el('download').disabled=true;el('code').textContent=ui[lang].edited;coach('idle');el('lessonReport').textContent='';delete el('lessonReport').dataset.status;}});
 loadSteps(steps);
}
const first=[{action:'takeoff',z:.8},{action:'land'}];
const square=[{action:'takeoff',z:.8},...[[.6,0],[.6,.6],[0,.6],[0,0]].map(([x,y])=>({action:'navigate',x,y,z:.8,speed:.3})),{action:'land'}];
function translate(){el('markerTemplate').textContent={ru:'Найди метку',kk:'Маркерді тап',en:'Find marker'}[lang];el('attemptDownload').textContent={ru:'Скачать отчёт попытки',kk:'Әрекет есебін жүктеу',en:'Download attempt report'}[lang];for(const key of ['panelLabel','notice','tokenLabel','first','square','check','download','run','stop','save','loadLabel','stateLabel','tokenLabel','reset'])el(key).textContent=ui[lang][key];document.documentElement.lang=lang;coach(coachState.code,coachState.step);}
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
function setBusy(value){busy=value;for(const id of ['run','check','first','square','load','language','token','save','reset','lesson','markerTemplate'])el(id).disabled=value;el('workspace').inert=value;}
async function refresh(){const status=await api('status');el('state').textContent=JSON.stringify(status,null,2);return status;}
async function stop(){aborted=true;try{await api('stop');message(ui[lang].stopping);coach('stop');await refresh();}catch(error){message(ui[lang].unknown+' '+error.message);coach('unknown');}}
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
   const command=await api('command',{name:action,arguments:arguments_,request_id:crypto.randomUUID()});
   coach('waiting',stepIndex+1);
   const deadline=Date.now()+60000;
   while(true){
    if(aborted)throw new Error(ui[lang].stopping);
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
document.addEventListener('visibilitychange',()=>{if(document.hidden&&busy)stop();});
window.addEventListener('pagehide',()=>{
 if(!session)return;
 aborted=true;
 fetch('/api',{method:'POST',keepalive:true,headers:{'Content-Type':'application/json','Authorization':'Bearer '+el('token').value},body:JSON.stringify({action:'stop'})}).catch(()=>{});
});
translate();initialise(first);
