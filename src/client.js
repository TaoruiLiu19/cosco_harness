window.__ModuleLoader__.load({
  id: "dsh-cosco-workbench",
  factory(require) {
    const React = require("react");
    const {jsx} = require("react/jsx-runtime");
    // __WORKBENCH__
    let current, sidebar;
    const syncEntry=()=>{
      if(current) current.host.toggleAttribute("data-has-sidebar",!!sidebar?.getClientRects().length);
    };
    function Overlay(){
      const ref=React.useRef(null);
      React.useEffect(()=>{
        const host=ref.current;
        const dispose=mount(host);
        current=host.shadowRoot;
        syncEntry();
        return ()=>{if(current===host.shadowRoot) current=null; dispose()};
      },[]);
      return jsx("div",{ref,"data-cosco-host":""});
    }
    function Entry({wide}){
      const ref=React.useRef(null);
      React.useEffect(()=>{
        sidebar=ref.current;
        const observer=new ResizeObserver(syncEntry);
        observer.observe(sidebar);
        syncEntry();
        return ()=>{observer.disconnect();sidebar=null;syncEntry()};
      },[]);
      return jsx("button",{
        ref,type:"button",title:"公司验算工作台","aria-label":"公司验算工作台",
        onClick:()=>current?.querySelector("#entry")?.click(),
        style:{display:"flex",justifyContent:"center",alignItems:"center",width:"100%",padding:"9px 4px",cursor:"pointer",background:"#005999",color:"#fff",borderRadius:"7px",fontWeight:600,fontSize:13},
        children:wide===false?"验":"公司验算工作台"
      });
    }
    function Mark({size=24}){
      const h=Math.round(size*0.66);
      return jsx("span",{style:{display:"block",width:size,height:h,borderRadius:3,background:"white url("+logo+") left center/"+(h*400/60)+"px "+h+"px no-repeat"}});
    }
    const Name=()=>jsx("strong",{children:"中远海运",style:{color:"var(--ink)",fontSize:15}});
    return {inject:["slots"],apply(ctx){
      for(const [name,Component] of [["shell.overlay",Overlay],["sidebar.footer.action",Entry],["sidebar.brand.mark",Mark],["sidebar.brand.name",Name],["conversation.hero.brand.mark",Mark]]){
        ctx.slots.inject(name,()=>ctx.slots.register({name,id:"cosco-"+name,order:5,priority:-10,registrant:"dsh-cosco-workbench"},Component));
      }
    }};
  }
});
