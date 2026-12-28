// Render the real WebView UI and local data providers with an isolated scratch profile.
const {chromium}=require("playwright");
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const {execFile}=require("node:child_process");
const read=file=>fs.readFileSync(file,"utf8");
const scratch=path.resolve("build/suite-check");
fs.mkdirSync(scratch,{recursive:true});
function bridge(kind,payload){
  const args=["-I","-B","-X","utf8",...(["survey","lashing"].includes(kind)?["src/"+kind+"_bridge.py"]:["src/engineering.py",kind])];
  return new Promise((resolve,reject)=>{
    const p=execFile("runtime/venv/Scripts/python.exe",args,{windowsHide:true,maxBuffer:24000000,env:{...process.env,COSCO_DATA:scratch,MPLCONFIGDIR:scratch}},(err,out)=>{
      if(err)return reject(err);
      try{resolve(JSON.parse(out))}catch(e){reject(e)}
    });
    p.stdin.end(payload);
  });
}
(async()=>{
 const browser=await chromium.launch({channel:"msedge",headless:true});
 try{
 const page=await browser.newPage({viewport:{width:1440,height:900}}),errors=[];
 page.setDefaultTimeout(14000);
 page.on("pageerror",e=>{errors.push(e.message);console.log(e.message)});
 await page.exposeFunction("engine",bridge);
 await page.exposeFunction("source",m=>read("src/"+m+"-panel.js"));
 await page.setContent('<!doctype html><body style="margin:0"><div id="app"></div></body>');
 await page.addScriptTag({content:"const style="+JSON.stringify(read("src/style.css"))+",logo='data:image/jpeg;base64,"+fs.readFileSync("assets/cosco.jpg").toString("base64")+"';\n"+["schema","forms","cad-blocks","drawings","workbench"].map(n=>read("src/"+n+".js")).join("\n")});
 await page.evaluate(()=>{
   const app=document.querySelector("#app");
   window.coscoDesktopPanels=true;
   window.chrome.webview={async postMessage(s){
     if(s.startsWith("load-")){
       const key=s.slice(5);
       const script=document.createElement("script");
       script.textContent=await source(key);document.body.append(script);
       if(key==="stability")app.stabilityReady();else if(key==="hoist")app.hoistReady();else app.extraReady(key);
     }else if(s.startsWith("engine:")){
       const [,id,kind,payload]=s.match(/^engine:(\d+):(\w+):([\s\S]*)$/);
       app.receive(+id,JSON.stringify(await engine(kind,payload)));
     }else if(s.startsWith("stable-save:"))app.receive(+s.split(":")[1],'{"name":""}');
   }};
   mount(app,"desktop");app.selectPage("home");
 });
 const $=s=>page.locator(s),task=i=>$(".task").nth(i).click(),shot=name=>page.screenshot({path:"build/suite-"+name+".png"});
 assert.equal(await $(".task").count(),5);
 assert.equal(await $(".suite-tools:visible").count(),0);
 await shot("home");
 for(const [i,name,selector] of [[0,"stable",".top-actions"],[2,"hoist",".ribbon"],[3,"survey",".sv-topbar"],[4,"lashing",".ls-ribbon"]]){
   await task(i);
   const get=i===0?s=>page.frameLocator("#stability-panel").locator(s):$;
   const bar=get(selector+".suite-tools");
   await bar.waitFor();
   if(i===2)await $(".mode-home").waitFor();
   if(i===0)await get("#nav button").first().waitFor();
   assert.equal(await $("#statusModule").innerText(),await $(".task").nth(i).innerText());
   for(const width of [1440,1024]){
     await page.setViewportSize({width,height:width===1440?900:720});
     const box=await bar.evaluate(b=>[b.offsetHeight,b.clientWidth,b.scrollWidth,Array.from(b.querySelectorAll("button.suite-action")).filter(x=>x.offsetWidth).map(x=>x.innerText)]);
     console.log(name,width,box.join(" "));
     const visible=await bar.evaluate(b=>Array.from(b.querySelectorAll(".suite-action:not(:disabled)")).filter(x=>x.offsetWidth).every(x=>{
       const [r,g,b]=getComputedStyle(x).color.match(/\d+/g).map(Number);
       return Math.max(r,g,b)<210;
     }));
     assert(visible,name+" toolbar contrast");
     assert.equal(box[0],41);assert(box[2]<=box[1]+1);assert.deepEqual(box[3].slice(0,3),["新建","打开","保存"]);
     assert.equal(await $(".systems").evaluate(el=>el.scrollWidth<=el.clientWidth),true);
     if(width===1440)await shot(name);
   }
   if(i===0){await get("#settings").click();await get("#settings-menu").waitFor();await page.keyboard.press("Escape")}
   if(i===3){await $(".sv-more").click();await $(".sv-menu").waitFor();await $(".sv-more").click()}
   if(i===4){
     await $(".ls-wrap input[data-key]").first().fill("12");
     assert.equal(await $("#statusSave").innerText(),"未保存");
     await $(".ls-ribbon [data-act=save]").click();assert.equal(await $("#statusSave").innerText(),"未保存");
     await task(3);await task(4);assert.equal(await $(".ls-wrap input[data-key]").first().inputValue(),"12");
   }
   await page.setViewportSize({width:1440,height:900});
 }
 assert.deepEqual(errors,[]);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
