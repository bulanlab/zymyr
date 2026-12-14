'use strict';
// Editor: "who is flying" picker from the teacher's class list. The server records every
// assessed attempt under this name; nothing here can mark an attempt as passed.
(()=>{
 const W={ru:{who:'Кто летает',none:'— выберите себя —'},kk:{who:'Кім ұшады',none:'— өзіңізді таңдаңыз —'},en:{who:'Who is flying',none:'— pick your name —'}};
 const el=id=>document.getElementById(id);
 const lang=()=>W[el('language').value]?el('language').value:'ru';
 const label=document.createElement('label');label.className='who';
 const span=document.createElement('span');const sel=document.createElement('select');sel.id='pilotPick';
 label.append(span,sel);sel.setAttribute('aria-label','Pilot');document.querySelector('.bar-end').prepend(label);label.hidden=true;
 async function api(action,data={}){const r=await fetch('/api',{method:'POST',headers:{'Content-Type':'application/json','Authorization':'Bearer '+el('token').value},body:JSON.stringify({action,...data}),signal:AbortSignal.timeout(3000)});const j=await r.json();if(!r.ok)throw new Error(j.code);return j;}
 async function load(){
  if(!el('token').value)return;
  try{const c=await api('class_get');label.hidden=!c.roster.length;
   if(sel.dataset.names!==JSON.stringify(c.roster)){sel.dataset.names=JSON.stringify(c.roster);sel.replaceChildren(new Option(W[lang()].none,''),...c.roster.map(n=>new Option(n,n)));}
   if(document.activeElement!==sel)sel.value=c.pilot||'';}catch{}
 }
 function texts(){span.textContent=W[lang()].who;if(sel.options[0])sel.options[0].text=W[lang()].none;}
 sel.addEventListener('change',()=>api('class_pilot',{pilot:sel.value||null}).catch(()=>{}));
 el('token').addEventListener('change',load);el('language').addEventListener('change',()=>setTimeout(texts));
 texts();setInterval(load,5000);
})();
