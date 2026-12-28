// External fixtures only. Drive the real browser file input, then the bundled Python adapter.
const fs=require('node:fs'), path=require('node:path'), {spawn}=require("node:child_process");
const {chromium}=require("playwright"),assert=require("node:assert/strict");
const cwd=path.resolve(process.argv[2]||"."),read=f=>fs.readFileSync(path.join(cwd,f),'utf8');
const bases=['E:/稳定性系统/examples','E:/HAILPVS/repo','E:/吊装/liftcalc/cases/crane'];
const jobs=bases.flatMap((base,i)=>fs.readdirSync(base,{recursive:true}).filter(x=>x.endsWith([".stab_model",".model","case.json"][i])).map(file=>({file:path.join(base,file),i})));
const python=path.join(cwd,'runtime/venv/Scripts/python.exe');
function native(kind,payload){
 return new Promise((resolve,reject)=>{
  const proc=spawn(python,['-I','-B','-X','utf8','src/engineering.py',kind],{cwd,windowsHide:true,env:{...process.env,MPLCONFIGDIR:path.resolve('build/verify/plot-cache')}});
  let stdout='',err='';proc.stdout.setEncoding('utf8').on('data',s=>stdout+=s);proc.stderr.setEncoding('utf8').on('data',s=>err+=s);
  proc.on("error",reject);proc.on('close',()=>{try{resolve(JSON.parse(stdout))}catch(e){reject(Error(err.slice(-250)))}});proc.stdin.end(payload);
 });
}
(async()=>{
 const b=await chromium.launch({channel:"msedge",headless:true}),issues=[];
 try{
 const cases=process.env.QUICK?jobs.filter(({file})=>/例3-1|示例5_|crane-00/.test(file)):jobs;
 const html='<!doctype html><meta charset="utf-8"><body style="margin:0"><div id="app"></div><script>const style='+JSON.stringify(read('src/style.css'))+',logo="data:image/jpeg;base64,'+fs.readFileSync(path.join(cwd,'assets/cosco.jpg')).toString("base64")+'";\n'+['schema','forms','cad-blocks','drawings','workbench'].map(k=>read('src/'+k+'.js')).join('\n')+
 '\nwindow.chrome.webview={postMessage(s){if(s.startsWith("engine:")){const [,id,kind,payload]=s.match(/^engine:(\\d+):(\\w+):([\\s\\S]*)$/);bridge(kind,payload).then(r=>document.querySelector("#app").receive(+id,JSON.stringify(r)))}}};mount(document.querySelector("#app"),"desktop");document.querySelector("#app").selectPage("home");</script>';

 const p=await b.newPage({viewport:{width:1500,height:940}});p.setDefaultTimeout(10000);
 p.on("pageerror",e=>{console.error(e.message);issues.push(e.message)});
 p.on("console",m=>{if(m.type()==="error")console.error(m.text().slice(0,200))});
 let last;
 await p.exposeFunction("bridge",async(kind,payload)=>{
   const data=await native(kind,payload);last=data;console.log(JSON.parse(payload).action,data.error||data.status||data.models?.length||data.cap?.status||data.content?.length);
   return data;
 });
 const get=s=>p.locator(s),click=s=>get(s).click(),shot=name=>p.screenshot({path:'build/hoist-'+name+'.png'});
 await p.setContent(html);
 await p.addScriptTag({content:read("src/hoist-panel.js")});
 await p.evaluate(()=>{const api=window.chrome.webview,send=api.postMessage;api.postMessage=s=>{if(s.startsWith("save:"))window.saved=s.slice(s.indexOf("\n")+1);else if(s.startsWith("agent:"))window.reply=JSON.parse(s.slice(6)).response;else send(s)}});
 async function open(file){await get("#file").setInputFiles(file);await get("#ok").waitFor();assert.match(await get("#title").innerText(),/^打开/);await click("#ok")}
 async function review(action){return p.evaluate(async action=>{await document.querySelector("#app").review(btoa(JSON.stringify({id:3,name:"cosco_review",args:{action}})));return window.reply},action)}
 try{
 await get(".task").nth(2).click();await get(".mode-home").waitFor();await shot("mode");await p.setViewportSize({width:1366,height:720});await shot("small");await p.setViewportSize({width:1500,height:940});
 await get(".attribution input").first().fill("试算");
 await click('[data-mode="single"]');await get(".load3d-svg").waitFor();await shot("single");
 assert.equal(await get(".sheet-open").count(),0);
 const inputs=get(".inspector input[type=number]");
 const values=[8,3,2,6,0.25,0,0,2,0.3,1];
 for(const [i,n] of values.entries()){assert.equal(await inputs.nth(i).inputValue(),"");await inputs.nth(i).fill(String(n))}
 await shot("filled");
 await get(".task").first().click();await get(".task").nth(2).click();
 await click(".inspector button.primary");
 await get(".inspector select").first().selectOption(JSON.stringify(["徐工","QY70K-1"]));
 await get(".inspector select").nth(2).selectOption("指定工作幅度");
 await get(".inspector label").filter({hasText:"指定工作幅度 / m"}).locator("input").fill("8");
 if(await get(".inspector select").count()>3)await get(".inspector select").nth(3).selectOption("manual");
 for(const [label,n] of [["吊钩组质量","0.616"],["吊具及索具质量","0.3"],["索具动载系数","1.1"],["负荷率上限","0.9"]])await get(".inspector label").filter({hasText:label}).locator("input").fill(n);
 await shot("crane");await click(".inspector button.primary");await get(".sheet-open svg").first().waitFor();await shot("result");
 const check=await review("calculate");assert.equal(check.fields.payload[2],"6");assert(check.result.cap);
 await get(".stage button").filter({hasText:"计算书预览"}).click();await get('iframe[title="设计计算书正文"]').waitFor();await get("dialog[open] button:visible").filter({hasText:/^关闭$/}).last().click();
 await get(".stage button").filter({hasText:"CAD 核图"}).click();await get(".cadview img").waitFor({timeout:18000});await click("#save");const saved=await p.evaluate(()=>window.saved);
 await click("#liftCase");const caseData=await p.evaluate(()=>window.saved);
 for(const buffer of [saved,caseData]){
  await open({name:"input.json",mimeType:"application/json",buffer:Buffer.from(buffer)});
  assert.equal(await inputs.first().inputValue(),"8");await click(".inspector button.primary");
  assert.equal(await get(".inspector select").nth(2).inputValue(),"指定工作幅度");
  await click(".inspector button.primary");await get(".sheet-open svg").first().waitFor();
 }
 await click("#liftHome");await click('[data-mode="dual"]');await get(".blankPlan").waitFor();await shot("dual");
 const dims=get(".four input");
 for(const [i,v] of ["12","3","3","6"].entries())await dims.nth(i).fill(v);
 const plot=get("svg.pick"),size=await plot.boundingBox();
 for(const [i,x] of [.25,.75,.5].entries()){
  await get(".point-tabs button").nth(i).click();await plot.click({position:{x:size.width*x,y:size.height*.5}});
 }
 await get(".point-editor input[type=number]").nth(2).fill("0");
 await get(".split-preview").waitFor();await shot("points");
 await click(".transfer .actions .primary");await get(".crane-picker").waitFor();await shot("dual-crane");await click("#save");const partial=await p.evaluate(()=>window.saved);await open({name:"partial.json",mimeType:"application/json",buffer:Buffer.from(partial)});await get(".split-preview").waitFor();
 const dir="E:/吊装/publish-liftcalc/cases";
 for(const file of fs.readdirSync(dir).filter(v=>/^rail.*\.json$/.test(v))){
  console.log(file);await open(path.join(dir,file));
  await get(".split-preview").waitFor();assert.equal(await get(".transfer-output").count(),0);
  for(let i=0;i<4;i++){await get(".workflow-nav li").nth(i).locator("[aria-current=step]").waitFor({timeout:2400});await click(".transfer .actions .primary")}
  await get(".transfer-output").waitFor({timeout:90000});assert.equal(last.status,"planned");assert.equal(last.drawings.length,4);await shot("dual-result");const reviewData=await review("read");assert(reviewData.result?.verdict,JSON.stringify(reviewData.error));console.log(reviewData.result.verdict);
 }
 await click("#new");await click("#ok");await get(".mode-home").waitFor();assert.equal(await get(".attribution input").first().inputValue(),"");
 assert.deepEqual(issues,[]);console.log("Hoist editor passed");
 }catch(e){await shot("failure");console.log((await get("#liftApp").innerText({timeout:1000}).catch(()=>"")).slice(-400));throw e}
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
