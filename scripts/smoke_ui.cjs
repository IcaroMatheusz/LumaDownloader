const { _electron: electron } = require(process.env.PLAYWRIGHT_MODULE || '../.tools/playwright/node_modules/playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const http = require('node:http');

(async () => {
  const executablePath = path.resolve(process.argv[2]);
  const output = path.resolve(process.argv[3]);
  fs.mkdirSync(output,{recursive:true});
  const fixture = path.resolve(process.argv[4]);
  const server = http.createServer((req,res)=> {
    if(req.url!='/fixture.webm') {res.writeHead(404);res.end();return;}
    res.writeHead(200,{'Content-Type':'video/webm','Content-Length':fs.statSync(fixture).size});
    fs.createReadStream(fixture).pipe(res);
  });
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  const env = {...process.env,LUMA_USER_DATA:path.join(output,'profile'),PATH:path.join(process.env.SystemRoot,'System32')};
  delete env.ELECTRON_RUN_AS_NODE;
  let app;
  const errors=[];
  try {
    app = await electron.launch({executablePath,env,cwd:output});
    let page = await app.firstWindow();
    page.on('pageerror',e=>errors.push(e.message));
    await page.waitForFunction(()=>!document.querySelector('#addButton').disabled);
    assert.match(await page.locator('#addButton').innerText(),/^Baixar$/);
    assert.equal(await page.locator('.tip-panel').count(),0);
    await app.evaluate(({BrowserWindow})=>BrowserWindow.getAllWindows()[0].setSize(1000,760));
    await page.screenshot({path:path.join(output,'compact.png')});
    await app.evaluate(({dialog})=>{dialog.showOpenDialog=async()=>({canceled:true,filePaths:[]});});
    const original = await page.locator('#quickFolder').innerText();
    await page.locator('#quickFolder').scrollIntoViewIfNeeded();
    await page.locator('#quickFolder').click();
    assert.equal(await page.locator('#quickFolder').innerText(),original);
    const destination=path.join(output,'destino ação com espaços');
    fs.mkdirSync(destination,{recursive:true});
    await app.evaluate(({dialog},folder)=>{dialog.showOpenDialog=async()=>({canceled:false,filePaths:[folder]});},destination);
    await page.locator('#quickFolder').click();
    await page.waitForFunction(folder=>document.querySelector('#quickFolder').textContent.includes(folder),destination);
    const url=`http://127.0.0.1:${server.address().port}/fixture.webm`;
    await page.locator('#linkInput').fill(url.replace('fixture','missing'));
    await page.locator('#addButton').click();
    assert.equal(await page.locator('#analysisStatus').isVisible(),true);
    await page.locator('#errorModal[open]').waitFor({timeout:60000});
    await page.locator('#errorModal button[value=close]').click();
    await page.locator('#linkInput').fill(url);
    await page.locator('#addButton').click();
    await page.waitForFunction(()=>document.querySelector('#queueList').textContent.includes('Concluído'),{},{timeout:120000});
    assert.match(await page.locator('#queueList').innerText(),/\.mp4/);
    await page.screenshot({path:path.join(output,'completed.png')});
    await app.evaluate(({BrowserWindow})=>BrowserWindow.getAllWindows()[0].setSize(800,600));
    await page.locator('#quickFolder').scrollIntoViewIfNeeded();
    await page.screenshot({path:path.join(output,'minimum.png')});
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth > innerWidth),false);
    await app.close();
    app=await electron.launch({executablePath,env,cwd:output});
    page=await app.firstWindow();
    page.on('pageerror',e=>errors.push(e.message));
    await page.waitForFunction(folder=>document.querySelector('#quickFolder').textContent.includes(folder),destination);
    assert.deepEqual(errors,[]);
    console.log('UI passed: launch, small windows, cancel/select folder, analysis, failure recovery, MP4 download, persisted destination, no renderer errors.');
  } finally { if(app) await app.close(); server.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
