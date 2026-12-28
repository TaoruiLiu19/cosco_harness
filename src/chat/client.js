window.__ModuleLoader__.load({
  id:"dsh-cosco-brand",
  factory(require) {
    const {jsx}=require("react/jsx-runtime");
    const logo="__COMPANY_JPEG__";
    function Mark({size=24}){
      const h=Math.round(size*0.68);
      return jsx("span",{"data-cosco-mark":"",style:{
        display:"inline-block",width:size,height:h,borderRadius:3,
        background:"white url("+logo+") left center/"+(h*400/60)+"px "+h+"px no-repeat"
      }});
    }
    const Name=()=>jsx("strong",{children:"中远海运",style:{fontSize:16,color:"var(--dsw-alias-brand-primary)"}});
    return {inject:["slots"],apply(ctx){
      // Override the two optional first-run panels without altering accounts,
      // model settings, or the authenticated local transport.
      for(const id of ["welcome-notice","deepseek-official"]){
        ctx.slots.inject("settings.onboarding",()=>ctx.slots.register({
          name:"settings.onboarding",id,priority:-15
        },()=>null));
      }
      ctx.effect(()=>{
        const sheet=document.createElement("style");
        sheet.textContent="__COMPANY_CSS__";
        document.head.append(sheet);
        document.documentElement.dataset.coscoChat="ready";
        window.chrome?.webview?.postMessage("cosco-ready");
        return ()=>{sheet.remove();delete document.documentElement.dataset.coscoChat};
      });
      for(const [name,component] of [["sidebar.brand.mark",Mark],["sidebar.brand.name",Name],["conversation.hero.brand.mark",Mark]]){
        ctx.slots.inject(name,()=>ctx.slots.register({name,id:"cosco-"+name,priority:-10},component));
      }
    }};
  }
});
