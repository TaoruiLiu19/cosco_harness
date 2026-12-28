// Build only the embedded editor. No web server, external assets or standalone entry.
import {createRequire} from "node:module"
import {pathToFileURL} from "node:url"
import path from "node:path"
import fs from "node:fs"
const dir=path.resolve("src/hoist-ui")
const resolve=createRequire(path.resolve(process.env.LIFT_VUE_ROOT||"E:/吊装/publish-liftcalc/frontend","package.json")).resolve
const {build}=await import(pathToFileURL(resolve("vite")))
const vue=(await import(pathToFileURL(resolve("@vitejs/plugin-vue")))).default
const result=await build({
  root:dir, configFile:false,publicDir:false,plugins:[vue()],
  resolve:{alias:{vue:resolve("vue/dist/vue.runtime.esm-bundler.js")}},
  define:{"process.env.NODE_ENV":JSON.stringify("production"),__VUE_OPTIONS_API__:false,__VUE_PROD_DEVTOOLS__:false},
  build:{lib:{entry:path.join(dir,"panel.ts"),formats:["iife"],name:"CoscoHoist",fileName:"hoist",cssFileName:"hoist"},write:false,cssCodeSplit:false,rollupOptions:{output:{inlineDynamicImports:true}}}
})
const out=(Array.isArray(result)?result[0]:result).output
const css=out.find(o=>o.fileName.endsWith(".css")).source
const js=out.find(o=>o.type==="chunk").code
fs.writeFileSync("src/hoist-panel.js","(()=>{const css="+JSON.stringify(css)+";\n"+js+"\nwindow.mountHoist=(root,api)=>CoscoHoist.mount(root,api,css);})();\n")