import {execFileSync} from "node:child_process";
import {existsSync,readFileSync as read,writeFileSync as write, mkdirSync,copyFileSync as copy} from "node:fs";
const text=file=>read(file,"utf8");
const data=file=>"data:image/jpeg;base64,"+read("assets/"+file+".jpg").toString("base64");
const dir="build/plugin";
mkdirSync(dir,{recursive:true});
for(const f of ["package.json","index.js","cordis.patch.yml"])copy("plugin/"+f,dir+"/"+f);
const css=text("src/style.css");
// Provide the same picker in the UI-only preview, without any project inputs.
const interpreter="runtime/venv/Scripts/python.exe";
const demoCatalog=existsSync(interpreter)?JSON.parse(execFileSync(interpreter,["-I","-B","-X","utf8","src/engineering.py","hoist"],{input:'{"action":"models"}',encoding:"utf8",windowsHide:true,maxBuffer:8*1024*1024})).models:[];
const hoist="window.hoistCatalog="+JSON.stringify(demoCatalog||[]).replaceAll("<","\\u003c")+";\n"+text("src/hoist-panel.js").replace(/<\/script/gi,"<\\/script");
const code="const style="+JSON.stringify(css)+",logo="+JSON.stringify(data("cosco"))+";\n"+text("src/schema.js")+"\n"+text("src/forms.js")+"\n"+text("src/cad-blocks.js")+"\n"+text("src/drawings.js")+"\n"+text("src/workbench.js");
write(dir+"/client.js",text("src/client.js").replace("// __WORKBENCH__",()=>hoist+"\n"+code));

const page=mode=>`<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; form-action 'none'">
<title>中远海运 · 大件运输验算工作台</title></head>
<body style="background:#edf4fb;margin:0"><div id="app"></div><script>${hoist}</script><script>${code}
mount(document.querySelector("#app"),"${mode}");</script></body></html>`;
write("离线预览.html",page("preview"));
write("build/package.json",JSON.stringify({
 name:"dsh-profile-desktop",private:true,
 dependencies:{"dsh-cosco-workbench":"0.1.0"},
 dsh:{profile:{bundles:["@deepseek-ai/dsh-base","@deepseek-ai/dsh-web-app","@deepseek-ai/dsh-desktop-host","dsh-cosco-workbench"]}}
},null,2));
