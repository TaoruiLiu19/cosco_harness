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
 let next=0;
 async function worker(){
  const p=await b.newPage({viewport:{width:1500,height:940}});p.setDefaultTimeout(8000);
  p.on('pageerror',e=>issues.push(e.message));
  let last;
  await p.exposeFunction("bridge",async(kind,payload)=>{
    const result=await native(kind,payload);last={kind,payload,result};return result;
  });
  const click=s=>p.locator(s).click(),get=s=>p.locator(s);
  await p.setContent(html);
  assert.equal(await get('form input').count(),0);
  for(;;){
   const j=next++;if(j>=cases.length)break;
   const {i,file}=cases[j];last=null;
   try{
    await get("#file").setInputFiles(file);
    await get("#ok").waitFor();
    assert.match(await get("#title").innerText(),/^打开/);
    await click("#ok");
    assert.equal(await get("#drawing > *").count(),0);
    if(process.env.ROUNDTRIP){
     const equal=await p.evaluate(async()=>{
       const root=document.querySelector("#app").shadowRoot,$=s=>root.querySelector(s);
       const values=()=>Object.fromEntries([...root.querySelectorAll("form input,form select")].map(el=>[el.id,el.value]));
       const original=values(),bridge=window.chrome.webview;let message;
       const old=bridge.postMessage;
       bridge.postMessage=m=>{if(m.startsWith("save:"))message=m;else old(m)};
       try{
        for(const command of ["#save","#nativeSave"]){
         message="";$(command).click();
         if(!message)return command+" "+$("#copy").textContent.slice(0,120);
         const split=message.indexOf("\n"),name=message.slice(5,split),json=message.slice(split+1);
         const files=new DataTransfer();
         files.items.add(new File([json],name));
         const picker=$("#file");picker.files=files.files;picker.dispatchEvent(new Event("change"));
         for(let t=0;t<100&&!$("#popup").open;t++)await new Promise(resolve=>setTimeout(resolve,8));
         if(!$("#popup").open||!$("#title").textContent.startsWith("打开"))return "未识别 "+name+" "+$("#copy").textContent;
         $("#ok").click();
         const loaded=values(),diff=Object.keys(original).filter(k=>loaded[k]!==original[k]);
         if(diff.length)return command+" "+diff.join(",");
        }
        return true;
       }finally{bridge.postMessage=old}
     });
     if(equal!==true)throw Error(String(equal));
     console.log(j+1,file,"round-trip OK");continue;
    }
    await click("#validate");
    await p.waitForFunction(()=>{const r=document.querySelector('#app').shadowRoot;return r.querySelector('#popup').open||!r.querySelector('#detail').disabled},null,{timeout:100000});
    if(await get("#popup").isVisible()){const text=await get("#copy").innerText();await click("#ok");throw Error(text.slice(0,230))}
    assert(last?.result.state);assert.equal(last.kind,["stable","bend","lift"][i]);
    if(i<2)assert(await get('#drawing img').isVisible(),"No native plate");
    if(i===2)assert(await get('#evidence tbody tr').count()>0);
    console.log(j+1,path.relative(bases[i],file),last.result.state,last.result.plate?.length||0);
    if(process.env.QUICK)await p.screenshot({path:'build/flow'+j+'.png'});
   }catch(e){issues.push([file,e.message.slice(0,300)]);console.log("ERROR",file,e.message.slice(0,230));await p.setContent('<body>');await p.reload();await p.setContent(html)}
  }
 }
 await Promise.all(Array.from({length:process.env.QUICK?1:3},worker));
 console.log("Models checked",cases.length,"issues",JSON.stringify(issues));assert(cases.length>0&&!issues.length);
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
