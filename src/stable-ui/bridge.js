// The editor uses only the parent workbench's bounded local calculation and file actions.
const port=window.panelApi;
const rawBytes=b64=>Uint8Array.from(atob(b64),c=>c.charCodeAt(0));
async function base64Blob(blob){
 return new Promise((resolve,reject)=>{
  const reader=new FileReader();reader.onload=()=>resolve(reader.result.split(",")[1]);
  reader.onerror=()=>reject(Error("文件读取失败"));reader.readAsDataURL(blob)
 });
}
const originalFetch=window.fetch.bind(window);
window.fetch=async (path,opts={})=>{
 if(String(path).startsWith("blob:"))return originalFetch(path);
 if(!String(path).startsWith("/api/"))throw Error("仅支持内置操作");
 const data=opts.body instanceof Blob?await base64Blob(opts.body):opts.body?JSON.parse(opts.body):null;
 const r=await port.call("stability",{path,data});
 if(r.blob)return new Response(rawBytes(r.blob),{headers:{"Content-Type":r.mime}});
 return new Response(JSON.stringify(r),{status:r.error?400:200,headers:{"Content-Type":"application/json"}});
};
async function libraryRequest(action,args){
 const r=await port.call("stability",{path:"/api/library/"+action,data:args});
 if(r.error)throw Error(r.error);return r.value
}
const draftID=Array.from(crypto.getRandomValues(new Uint32Array(4)),x=>x.toString(16)).join("-");
window.pywebview={api:{
 ...Object.fromEntries(["write","clear","list","preview","restore","discard","confirm"].map(k=>[k+"_recovery",(...args)=>port.call("stability",{path:"/api/draft/"+k,data:{id:draftID,args}})])),
 open_project:async()=>null,clear_project:async()=>{},
 save_project:async snapshot=>{
   const name=projectFileStem(snapshot)+".stab_model";
   const result=await port.save(name,JSON.stringify(snapshot,null,2));
   return result?{name:result,path:result,binding:null}:null
 },
 save_export:async(name,bytes)=>{
   const value=await port.save(name,name.toLowerCase().endsWith(".json")?new TextDecoder().decode(rawBytes(bytes)):bytes);
   return value?{name:value}:null
 },
 verify_review:()=>port.call("verifyarchive",{}),
 ...Object.fromEntries(["list","add","read","remove"].map(k=>["library_"+k,(...args)=>libraryRequest(k,args)]))
}};
