// From the repository root, run with Playwright on NODE_PATH and Chromium in PATH.
const { chromium } = require('playwright');
const fs = require('node:fs');
const { execFileSync } = require('node:child_process');
const dir = 'mods/chrysaki-t3-stats/server';
const out = 'research/motion';
const templates = fs.readdirSync(dir + '/icons').map(file =>
  '<template id="icon-' + file.slice(0,-4) + '">' + fs.readFileSync(dir + '/icons/' + file) + '</template>').join('');

const roundTwo = process.argv.includes("--round2");

async function run(browser, variant, record) {
  const artifact = roundTwo ? "round2-" + variant : variant;
  const context = await browser.newContext({viewport:{width:520,height:360},
    reducedMotion: variant === 'reduced' ? 'reduce' : 'no-preference',
    recordVideo: record ? {dir:out,size:{width:520,height:360}} : undefined});
  try {
    const page = await context.newPage();
    const revision = variant === 'before' ? '7569819' : roundTwo ? null : '11df1c3';
    const html = revision ? execFileSync('git',['show',revision + ':' + dir + '/index.html'],{encoding:'utf8'}) :
      fs.readFileSync(dir + '/index.html','utf8');
    await page.addInitScript(record => {
      window.setInterval = () => 0;
      window.fixture = {sessions:[]};
      let initial = true;
      window.fetch = async () => {
        if (record && initial) await new Promise(resolve => setTimeout(resolve, 400));
        initial = false;
        return {ok:!!window.fixture,json:async () => window.fixture};
      };
    }, record);
    await page.route('http://panel.test/', route => route.fulfill({contentType:'text/html',body:html.replace('<!-- bundled icons -->',templates)}));
    await page.goto('http://panel.test/');
    await page.waitForFunction(() => document.querySelector('#status').textContent === 'live');
    if (variant === 'long') await page.addStyleTag({content:':root{--motion-enter:220ms;--motion-data:200ms;--motion-signal:180ms}'});
    const cdp = await context.newCDPSession(page);
    await cdp.send('Performance.enable');
    const cpu = async () => (await cdp.send('Performance.getMetrics')).metrics.find(x=>x.name==='TaskDuration').value;
    const start = await cpu();
    const result = await page.evaluate(async ({record}) => {
      let seed = 21, shift = 0;
      const observer = new PerformanceObserver(list => {for(const item of list.getEntries()) shift += item.value});
      observer.observe({type:'layout-shift'});
      const wait = ms => new Promise(resolve=>setTimeout(resolve,ms));
      const frame = () => new Promise(resolve=>requestAnimationFrame(resolve));
      const samples = [];
      for(let i=0;i<(record?1:10);i++){
        seed = (seed*48271)%2147483647;
        const session = {sessionId:'one',cwd:'/dev/chrysaki',model:'Sonnet',turns:15,toolCalls:42,
          updatedAt:1000000,limits:[{label:'5h usage',usedPercent:40+seed%10}]};
        const data = {now:1000000,sessions:[session]};
        window.fixture={sessions:[]}; await poll(); await wait(record?450:230);
        for(const kind of ['insert','bar','threshold','status']){
          const previous = document.querySelector('.fill')?.getBoundingClientRect().width;
          if(kind==='bar') session.limits[0].usedPercent=75;
          if(kind==='threshold') session.limits[0].usedPercent=93;
          session.turns++;
          window.fixture=kind==='status'?null:data;
          await frame();
          const t=performance.now();
          await poll();
          let first, frames=0;
          do {
            await frame(); frames++;
            if(first===undefined && (kind!=='bar'||document.querySelector('.fill').getBoundingClientRect().width!==previous)) first=performance.now()-t;
          } while(document.getAnimations().some(a=>a.playState==='running'||a.pending));
          const settled=performance.now()-t;
          samples.push({kind,first,settled,frames});
          if(record) await wait(450);
        }
      }
      if(record){
        const session={sessionId:'one',cwd:'/dev/chrysaki',updatedAt:0,limits:[{label:'5h usage',usedPercent:82}]};
        window.fixture={sessions:[session],now:1000000};await poll();await wait(500);
        window.fixture={sessions:[]};await poll();await wait(500);
      }
      return {samples,shift};
    },{record});
    result.cpuMs=((await cpu())-start)*1000;
    if(!record) {
      const steadyStart = await cpu();
      result.stream = await page.evaluate(async () => {
        const session = {sessionId:'one',cwd:'/dev/chrysaki',model:'Sonnet',updatedAt:1000000,limits:[{label:'5h usage',usedPercent:36}]};
        window.fixture={sessions:[session],now:1000000};
        let frames=0, handle;
        const tick=()=>{frames++;handle=requestAnimationFrame(tick)};
        const start=performance.now();
        tick();
        for(let i=0;i<30;i++){
          session.turns=i;
          session.limits[0].usedPercent=36+i;
          await poll();
          await new Promise(resolve=>setTimeout(resolve,150));
        }
        cancelAnimationFrame(handle);
        return {frames, elapsed:performance.now()-start};
      });
      result.stream.cpuMs=((await cpu())-steadyStart)*1000;
    }
    if(!record) fs.writeFileSync(out+'/'+artifact+'.json',JSON.stringify(result,null,2)+'\n');
    if(record){
      await page.locator('h1 .icon').hover();
      await page.waitForTimeout(450);
    }
    if(record){const video=page.video(); await page.close(); fs.renameSync(await video.path(),out+'/'+artifact+'.webm');}
  } finally {await context.close();}
}

(async()=>{
  const browser=await chromium.launch({executablePath:'/usr/bin/chromium',args:['--renderer-process-limit=2']});
  try {
    for(const mode of (roundTwo ? ['after','reduced'] : ['before','after','long','reduced'])) await run(browser,mode,false);
    for(const mode of (roundTwo ? ['after','reduced'] : ['before','after','reduced'])) await run(browser,mode,true);
  } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1});
