// Run from repository root with the same Playwright environment as replay.cjs.
const { chromium } = require('playwright');
const fs = require('node:fs');
const { execFileSync } = require('node:child_process');
const dir = 'mods/chrysaki-t3-stats/server';
const templates = fs.readdirSync(dir+'/icons').map(file =>
  '<template id="icon-'+file.slice(0,-4)+'">'+fs.readFileSync(dir+'/icons/'+file)+'</template>').join('');
const revisions = {before:'7569819',round1:'11df1c3',round2:null};
async function trial(browser, mode, profile) {
  const page = await browser.newPage({viewport:{width:520,height:360}});
  try {
    const path = dir+'/index.html';
    const html = revisions[mode] ? execFileSync('git',['show',revisions[mode]+':'+path],{encoding:'utf8'}) : fs.readFileSync(path,'utf8');
    await page.addInitScript(()=>{
      window.setInterval=()=>0;
      window.session={sessionId:'one',cwd:'/dev/chrysaki',model:'Sonnet',updatedAt:1000000,turns:1,limits:[{label:'5h usage',usedPercent:36}]};
      window.fetch=async()=>({ok:true,json:async()=>({sessions:[window.session],now:1000000})});
    });
    await page.route('http://panel.test/',route=>route.fulfill({contentType:'text/html',body:html.replace('<!-- bundled icons -->',templates)}));
    await page.goto('http://panel.test/');
    await page.waitForTimeout(250);
    const client=await page.context().newCDPSession(page);
    await client.send('Performance.enable');
    const metrics=async()=>Object.fromEntries((await client.send('Performance.getMetrics')).metrics.map(m=>[m.name,m.value]));
    const events=[];
    if(profile) {
      client.on('Tracing.dataCollected', data=>events.push(...data.value));
      await client.send('Tracing.start',{categories:'devtools.timeline,blink.user_timing',transferMode:'ReportEvents'});
    }
    const initial=await metrics();
    const counts=await page.evaluate(async (profile)=>{
      const counts={long:0,shift:0,pollMs:0};
      const observers=['longtask','layout-shift'].map(type=>{
        const consume=entries=>{for(const item of entries) {
          if(type==='longtask') counts.long++; else counts.shift+=item.value;
        }};
        const observer=new PerformanceObserver(list=>consume(list.getEntries()));
        observer.observe({type});
        return ()=>{consume(observer.takeRecords());observer.disconnect()};
      });
      for(let i=1;i<=(profile?1:60);i++){
        session.turns++;
        session.limits[0].usedPercent=36+(i<=30?i:60-i);
        const start=performance.now();
        await poll();
        counts.pollMs+=performance.now()-start;
        await new Promise(resolve=>setTimeout(resolve,150));
      }
      observers.forEach(stop=>stop());
      return counts;
    },profile);
    const end=await metrics();
    for(const key of ['TaskDuration','LayoutDuration','RecalcStyleDuration','ScriptDuration','LayoutCount','RecalcStyleCount'])
      counts[key]=(end[key]-initial[key])*(key.endsWith('Duration')?1000:1);
    if(profile) {
      const complete=new Promise(resolve=>client.once('Tracing.tracingComplete',resolve));
      await client.send('Tracing.end');
      await complete;
      const main=events.find(event=>event.name==='thread_name' && event.args.name==='CrRendererMain');
      if(!main) throw Error('renderer main thread missing from trace');
      counts.trace={};
      for(const name of ['Paint','PrePaint','UpdateLayerTree','Layerize','Commit','UpdateLayoutTree','Layout']){
        const spans=events.filter(event=>event.pid===main.pid && event.tid===main.tid && event.name===name && event.ph==='X');
        counts.trace[name]={count:spans.length,ms:spans.reduce((sum,event)=>sum+event.dur/1000,0)};
      }
    }
    return counts;
  } finally {await page.close();}
}
(async()=>{
  const browser=await chromium.launch({executablePath:'/usr/bin/chromium',args:['--renderer-process-limit=2']});
  try {
    const modes=Object.keys(revisions);
    const results={profile:{},stream:{}};
    for(const mode of modes){results.profile[mode]=await trial(browser,mode,true);results.stream[mode]=[];}
    if(process.argv.includes('--profile-only')){
      fs.writeFileSync('research/motion/profile.json',JSON.stringify(results.profile,null,2)+'\n');
      return;
    }
    for(let i=0;i<10;i++){
      for(let j=0;j<modes.length;j++){
        const mode=modes[(i+j)%modes.length];
        results.stream[mode].push(await trial(browser,mode,false));
      }
      fs.writeFileSync('research/motion/stream.json',JSON.stringify(results,null,2)+'\n');
    }
  } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1});
