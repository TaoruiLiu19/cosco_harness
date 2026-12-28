// Keep the original unsaved-change dialog and the browser's local file picker.
openModel=()=>{if(!editor.projectBusy)$("#file").click()};
$("#open-model").onclick=openModel;
const readProjectFile=WorkbenchApi.readProject;
WorkbenchApi.readProject=async file=>{
 const raw=await readProjectFile(file);
 return raw.format==="cosco-engineering-2"&&raw.module===0?port.legacy(raw):raw
};
$("#import-plan").onclick=()=>port.action("document");
$("#ask-ai").onclick=()=>port.action("review");
document.addEventListener("click",async e=>{
 const anchor=e.target.closest("a[download]");
 if(!anchor||anchor.getAttribute("href")!=="/api/route-table-template")return;
 e.preventDefault();
 const response=await fetch("/api/route-table-template");
 if(response.ok)await saveExport(await response.blob(),anchor.download);
});
const installEditorProject=installProject;
let applySuggestion=false;
installProject=(...args)=>{installEditorProject(...args);if(!applySuggestion)port.reset()};
let sent=-1,shown;
function publish(){
 if(editor.editVersion===sent&&shown===editor.result)return;
 sent=editor.editVersion;shown=editor.result;
 const summary=shown?.results?.assessment;
 port.changed(structuredClone(editor.model),summary?{
   engine:"稳定性系统",state:summary.state,rows:summary.rows.map(x=>[x.label,x.display,x.detail]),notes:shown.warnings,advice:summary.advice
 }:null);
}
for(const key of ["replaceModel","edit","acceptCalculation","invalidate"]){
 const original=editor[key];if(!original)continue;
 editor[key]=function(...args){const ret=original.apply(this,args);queueMicrotask(publish);return ret}
}
window.stableEditor={
 apply(model,edited=false){applySuggestion=edited;try{installProject(prepareProject(edited?{...blankModel(),...model}:model),null,undefined,edited);publish()}finally{applySuggestion=false}},
 async calculate(){await run();publish()},
 read(){publish();return structuredClone(editor.model)},
 open:openModel
};
publish();
port.ready(window.stableEditor);
