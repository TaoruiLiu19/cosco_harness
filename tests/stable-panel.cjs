// External fixtures only. Drive the real browser file input, then the bundled Python adapter.
const fs=require('node:fs'), path=require('node:path'), {spawn}=require("node:child_process");
const {chromium}=require("playwright"),assert=require("node:assert/strict");
const cwd=path.resolve(process.argv[2]||"."),read=f=>fs.readFileSync(path.join(cwd,f),'utf8');
const bases=['E:/稳定性系统/examples','E:/HAILPVS/repo','E:/吊装/liftcalc/cases/crane'];
const jobs=bases.flatMap((base,i)=>fs.readdirSync(base,{recursive:true}).filter(x=>x.endsWith([".stab_model",".model","case.json"][i])).map(file=>({file:path.join(base,file),i})));
const python=path.join(cwd,'runtime/venv/Scripts/python.exe');
function native(kind,payload){
 return new Promise((resolve,reject)=>{
  const proc=spawn(python,['-I','-B','-X','utf8','src/engineering.py',kind],{cwd,windowsHide:true,env:{...process.env,COSCO_DATA:path.resolve('build/verify/stability-check'),MPLCONFIGDIR:path.resolve('build/verify/plot-cache')}});
  let stdout='',err='';proc.stdout.setEncoding('utf8').on('data',s=>stdout+=s);proc.stderr.setEncoding('utf8').on('data',s=>err+=s);
  proc.on("error",reject);proc.on('close',()=>{try{resolve(JSON.parse(stdout))}catch(e){reject(Error(err.slice(-250)))}});proc.stdin.end(payload);
 });
}
(async()=>{
 const b=await chromium.launch({channel:"msedge",headless:true}),issues=[];
 try{
 fs.mkdirSync('build/verify/stability-check',{recursive:true});
 const cases=process.env.QUICK?jobs.filter(({file})=>/例3-1|示例5_|crane-00/.test(file)):jobs;
 const html='<!doctype html><meta charset="utf-8"><body style="margin:0"><div id="app"></div><script>const style='+JSON.stringify(read('src/style.css'))+',logo="data:image/jpeg;base64,'+fs.readFileSync(path.join(cwd,'assets/cosco.jpg')).toString("base64")+'";\n'+['schema','forms','cad-blocks','drawings','workbench'].map(k=>read('src/'+k+'.js')).join('\n')+
 '\nwindow.chrome.webview={postMessage(s){if(s.startsWith("engine:")){const [,id,kind,payload]=s.match(/^engine:(\\d+):(\\w+):([\\s\\S]*)$/);bridge(kind,payload).then(r=>document.querySelector("#app").receive(+id,JSON.stringify(r)))}}};mount(document.querySelector("#app"),"desktop");document.querySelector("#app").selectPage("home");</script>';

 const p=await b.newPage({viewport:{width:1540,height:950}});p.setDefaultTimeout(10000);
 p.on("pageerror",e=>{console.error(e.stack?.slice(0,330));issues.push(e.message)});
 p.on("console",m=>{if(m.type()==="error")console.error(m.text().slice(0,220))});
 await p.exposeFunction("bridge",async(kind,payload)=>{
   const data=await native(kind,payload);
   if(data.error)issues.push(JSON.parse(payload).path+": "+data.error);
   console.log(kind,JSON.parse(payload).path,data.error||data.blob?.length||"ok");
   return data;
 });
 const shot=name=>p.screenshot({path:"build/stability-"+name+".png"});
 await p.setContent(html);
 await p.addScriptTag({content:read("src/stability-panel.js")});
 await p.evaluate(()=>{window.coscoDesktopPanels=true;const api=window.chrome.webview,send=api.postMessage;api.postMessage=s=>{
    if(s.startsWith("stable-save:")){
      window.saved=s.slice(s.indexOf("\n")+1);document.querySelector("#app").receive(Number(s.split(":")[1]),JSON.stringify({name:"test.stab_model"}))
    }else send(s)}});
 await p.locator(".task").first().click();
 const f=p.frameLocator("#stability-panel"),get=s=>f.locator(s),click=async s=>get(s).click();
 try{
 await get("#nav button").first().waitFor();await shot("empty");
 console.log("pages",await get("#nav button").allTextContents());
 await click("#open-vehicles");await get("#library[open]").waitFor();await get("#library[open]:not([aria-busy])").waitFor();await shot("library");await p.keyboard.press('Escape');
 const dir="E:/稳定性系统/examples";
 const model=fs.readdirSync(dir).find(v=>v.startsWith("例3-1")&&v.endsWith(".stab_model"));
 await get("#file").setInputFiles(path.join(dir,model));
 await p.waitForFunction(()=>document.querySelector("#app").shadowRoot.querySelector("#stability-panel").contentWindow.stableEditor?.read().m1_t);
 for(const index of [1,2,3,4]){
  await get("#nav button").nth(index).click();await shot("page"+index)
 }
 await click("#save");await p.waitForFunction(()=>window.saved);
 await click("#calculate");
 await get("#results-page").waitFor({timeout:35000});
 await shot("results");await click("#result-tab-process");await shot("steps");
 await click("#result-tab-drawings");
 await p.waitForFunction(()=>document.querySelector("#app").shadowRoot.querySelector("#stability-panel").contentDocument.querySelector("#drawing-image")?.naturalWidth>0,null,{timeout:45000});
 await shot("drawing");
 await click("#back-input");
 await p.locator(".task").nth(1).click();await p.locator(".task").first().click();
 assert(await get("#input-page").isVisible());
 const frame=await p.locator("#stability-panel").elementHandle().then(a=>a.contentFrame());
 const files=fs.readdirSync(dir).filter(v=>v.endsWith(".stab_model"));
 const models=files.map(f=>JSON.parse(fs.readFileSync(path.join(dir,f),"utf8").replace(/^\uFEFF/,"")));
 for(const data of models)await frame.evaluate(model=>{
   const ed=window.stableEditor;
   ed.apply(model);const copy=ed.read();ed.apply(copy);
   if(JSON.stringify(ed.read())!==JSON.stringify(copy))throw Error("roundtrip failed "+model.case_name);
 },data);
 console.log("Stability round trips",files.length);
 await frame.evaluate(data=>window.stableEditor.apply(data),models[files.indexOf(model)]);
 for(const i of [1,2,4,5]){
  await get("#nav button").nth(i).click();
  if(i===4&&await get("#field-beam_enabled").count())await get("#field-beam_enabled").selectOption("true");
  await get("#page-schematic svg").first().waitFor();
  const linked=await frame.evaluate(()=>{
    for(const part of document.querySelectorAll("[data-sch-field]")){
      const attr=part.dataset.schField;
      const input=document.querySelector('[data-field="'+attr+'"] input:not([disabled]),[data-field="'+attr+'"] select:not([disabled])');
      if(!input)continue;
      part.dispatchEvent(new MouseEvent("click",{bubbles:true}));
      if(input===document.activeElement)return attr;
    }return false
  });
  console.log("schematic",i,linked);assert(linked);
  await shot("guide"+i);
 }
 await get("#nav button").nth(3).click();
 await get("#field-explicit_layout").selectOption("true");
 await get("select[data-station]").first().waitFor();
 await get("select[data-suspension-row]").first().selectOption("A");
 assert.equal(await get("select[data-station]").first().inputValue(),"A");
 await shot("table");
 await click("#new-model");await click("#project-unsaved button[value=discard]");await get("#field-case_name").waitFor();
 assert.equal(await get("#field-case_name").inputValue(),"");
assert.deepEqual(issues,[]);console.log("Stability passed");
 }catch(e){console.log(String(e).slice(0,440));await shot("failure").catch(()=>{});console.error(await get("body").innerText({timeout:500}).then(s=>s.slice(-340)).catch(()=>"-"));throw e}
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
