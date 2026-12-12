'use strict';
// M07: the browser editor against the real PX4/Gazebo service (not the test double).
// Runs in a Playwright container that shares the SITL container's loopback network;
// tools/run_acceptance.py starts both. Landings are confirmed from PX4 telemetry here
// and independently from Gazebo's model pose by sim/checks/web_hold.py.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {chromium}=require('playwright');
const base=process.env.ZYMYR_URL||'http://127.0.0.1:8080';
const token=process.env.ZYMYR_TOKEN;
const out=process.env.ZYMYR_WEB_OUT||'/out';
const LESSON_MS=15*60*1000;   // simulated flight at 0.2-0.4x real time
const results=[];

async function api(action,payload={}){
 const response=await fetch(base+'/api',{method:'POST',headers:{Authorization:'Bearer '+token},body:JSON.stringify({action,...payload})});
 return {status:response.status,body:await response.json()};
}
async function status(){return (await api('status')).body;}
async function until(predicate,timeoutMs,what){
 const deadline=Date.now()+timeoutMs;
 while(Date.now()<deadline){const value=await predicate();if(value)return value;await new Promise(r=>setTimeout(r,250));}
 throw new Error('Timed out: '+what);
}
const landed=async what=>until(async()=>{const s=await status();return s.telemetry_fresh&&s.landed&&!s.armed&&s;},5*60*1000,what+' landing (PX4 telemetry)');
const armed=async what=>until(async()=>{const s=await status();return s.armed&&s;},3*60*1000,what+' arming');
async function reset(){await landed('before reset');const r=await api('reset');assert.equal(r.status,200,JSON.stringify(r.body));}

async function open(browser){
 const page=await browser.newPage({viewport:{width:1400,height:1200}});
 page.errors=[];page.on('pageerror',error=>page.errors.push(error.message));
 await page.goto(base+'/editor');
 await page.fill('#token',token);
 return page;
}

async function lesson(browser,button,lessonId){
 await reset();
 const page=await open(browser);
 await page.click(button);
 assert.equal(await page.locator('#lesson').inputValue(),lessonId);
 await page.click('#run');
 // Highlighting follows the command PX4 is executing.
 await page.waitForFunction(()=>!!document.getElementById('workspace').dataset.activeBlock,{},{timeout:120000});
 await page.waitForFunction(()=>document.getElementById('lessonReport').dataset.status,{},{timeout:LESSON_MS});
 const verdict=await page.locator('#lessonReport').getAttribute('data-status');
 const text=await page.locator('#lessonReport').textContent();
 await page.waitForFunction(()=>!document.getElementById('run').disabled,{},{timeout:60000});
 const final=await landed(lessonId);
 const download=page.waitForEvent('download');await page.click('#attemptDownload');
 const attempt=JSON.parse(fs.readFileSync(await (await download).path(),'utf8'));
 fs.writeFileSync(out+'/attempt-'+lessonId+'.json',JSON.stringify(attempt,null,1));
 results.push({check:'lesson '+lessonId,verdict,text,source:attempt.source,samples:attempt.evidence&&attempt.evidence.samples.length,final:{landed:final.landed,armed:final.armed}});
 assert.equal(verdict,'passed',text);
 assert.equal(attempt.source,'PX4Backend');
 assert.equal(attempt.assessment.status,'passed');
 assert(attempt.evidence.samples.length>20);
 assert(!JSON.stringify(attempt).includes(token));
 assert.deepEqual(page.errors,[]);
 await page.close();
}

async function interrupt(browser,name,how,reasons){
 await reset();
 const page=await open(browser);
 await page.click('#square');
 await page.click('#run');
 await armed(name);
 await new Promise(r=>setTimeout(r,3000));
 await how(page);
 const final=await landed(name);
 results.push({check:name,reason:final.reason,latched:final.latched});
 assert(final.latched,name+' did not latch');
 assert(reasons.includes(final.reason),name+': '+final.reason);
 if(!page.isClosed()){assert.deepEqual(page.errors,[]);await page.close();}
}

(async()=>{
 assert(token,'ZYMYR_TOKEN is required');
 fs.mkdirSync(out,{recursive:true});
 const browser=await chromium.launch({headless:true});
 try{
  await lesson(browser,'#first','01_first_takeoff');
  await lesson(browser,'#square','02_square');
  await lesson(browser,'#markerTemplate','03_find_marker');
  await interrupt(browser,'stop button',async page=>{await page.click('#stop');},['USER_STOP']);
  // Closing the tab: the page stops the mission; failing that, the 2 s lease expires.
  await interrupt(browser,'tab closed',async page=>{await page.close({runBeforeUnload:true});},['USER_STOP','LEASE_EXPIRED','SESSION_CLOSED']);
  // Losing HTTP: nothing reaches the service any more, so only the lease can land it.
  await interrupt(browser,'HTTP lost',async page=>{await page.route('**/api',route=>route.abort());},['LEASE_EXPIRED']);
  await reset();
  fs.writeFileSync(out+'/result.json',JSON.stringify({passed:true,backend:'PX4Backend (SITL)',checkedAt:new Date().toISOString(),results},null,1));
  console.log('Browser editor checks passed against PX4 SITL');
 }catch(error){
  fs.writeFileSync(out+'/result.json',JSON.stringify({passed:false,error:String(error&&error.stack||error),results},null,1));
  throw error;
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exit(1);});
