// Inline the adapted panel, diagrams and manual. No loopback server or installed editor required.
const fs=require("node:fs"),path=require("node:path");
const ts=require(process.env.COSCO_TYPESCRIPT||"E:/稳定性系统/node_modules/typescript");
const read=n=>fs.readFileSync(path.resolve("src/stable-ui",n),"utf8");
const sources=JSON.parse(read("tsconfig.json")).files.map(read).join("\n");
const js=ts.transpileModule(sources,{compilerOptions:{target:ts.ScriptTarget.ES2020,module:ts.ModuleKind.None}}).outputText;
const html=read("index.html").replace(/<link rel="stylesheet".*?>/,"").replace(/<script src="\/docs.js">.*<\/script>/,"");
const css=read("style.css")+read("cosco.css");
const script=read("bridge.js")+"\n"+read("docs.js")+"\n"+js+"\n"+read("adapter.js");
const pack={html,css,script};
fs.writeFileSync("src/stability-panel.js","window.coscoStability="+JSON.stringify(pack)+";\n");
