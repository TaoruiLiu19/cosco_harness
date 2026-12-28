// Source model keys stay identical to the local solvers wherever possible.
const structuredTypes=new Set(["grid","stop-grid","stop-properties","beam-zones","springs","circuit-ratings","route-section-list","json"]);
const inputOptions=t=>Array.isArray(t)?t.map(x=>Array.isArray(x)?x:[String(x),String(x)]):t==="bool"?[["true","是"],["false","否"]]:null;
const displayUnit=t=>inputOptions(t)||structuredTypes.has(t)||["text","date"].includes(t)?"":t;
const stringifyValue=v=>v==null?"":typeof v==="object"?JSON.stringify(v):String(v);
const moduleNames=["运输稳定性","弯道通过性","吊装能力"];
function engineeringModule(i){
  const data=sourceForms[i]();
  const spec=(name,title,views,results,groups,icons)=>({
    name,title,views,results,catalog:data.catalog,groups:groups.map(([label,fields],i)=>[icons[i],label,fields])
  });
  if(i===0)return spec(moduleNames[i],"工程图纸",["编点图","侧视图","装载平面"],["给定横坡","水平单悬架静载","双向纵坡","侧风校核"],
      data.groups,["file","blocks","truck","supports","dim","sliders","weather","road"]);
  if(i===1)return spec(moduleNames[i],"弯道通过性检验图",["轨迹叠加","单车位置"],["内缘净空","外缘净空","扫掠宽度","所需转向角"],
      data.groups,["road","dim","truck","truck","blocks","supports"]);
  const machines=[...new Set(data.catalog.map(r=>r.brand+" "+r.model))];
  const setups=[...new Set(data.catalog.map(r=>r.config).filter(Boolean))];
  return spec(moduleNames[i],"吊装立面图",[],["反查结论","临界工况","起升高度","负荷率"],[
      ["工况输入",[["lift","吊装方式",["单机吊装","双机抬吊"]],["kind","验算类型",[["crane.capability","能力反查"],["crane.select","定臂长查表"]]],["model","主吊机型",machines],["config","性能表配置",setups],["task_mode","任务",["最远幅度","指定幅度"]],["payload","吊物质量","t"],["hook_mass","吊钩质量","t","能力反查留空时按机型库查询主钩自重"],["rigging","索具质量","t"],["dynamic_factor","动载系数",""],["limit","负荷率上限","", "小数。如 0.90 表示 90%。反查留空按原程序默认值。"],["required_lift_height","要求钩高","m"]]],
      ["幅度与臂长",[["target_radius","指定幅度","m","指定幅度任务必须填写。"],["boom_len","主臂长度","m","定臂长查表时使用。能力反查时仅用于预览。"]]],
      ["副吊配置",[["second","副吊机型",machines],["left_share","主吊分配比例","", "输入 0 到 1 之间的小数。"],["asynchronism","不同步系数",""]]],
      ["支腿与查表",[["machine_mass","整机自重","t"],["jib_installed","已装副臂","bool"],["region","作业区域",["360","侧方","后方","前方"]],["fifth_outrigger","第五支腿","bool"],["lx","纵向跨距","m"],["ly","横向跨距","m"],["ex","纵向偏心","m"],["ey","横向偏心","m"],["plate_area","垫板面积","m²"],["capacity_table","自带性能表","json"]]],
      ["示意图尺寸",[["width","吊物宽度","m"],["height","吊物高度","m"],["extra","副吊幅度","m"],["auxboom","副吊臂长","m"]]]
    ],["hook","truck","supports","dim","grid"] );
}
function fieldsFor(m){return m.groups.flatMap(g=>g[2])}
function formValues(m,data){
  return Object.fromEntries(fieldsFor(m).map(([k])=>[k,stringifyValue(data[k])]));
}
function validField([key,label,type],raw){
  if(!raw)return;
  const opts=inputOptions(type);
  if(opts&&!opts.some(([v])=>v===raw))throw Error(label+" 的选项不匹配："+raw.slice(0,45));
  if(structuredTypes.has(type)){
    try{JSON.parse(raw)}catch{throw Error(label+" 需要有效的 JSON 结构。")}
  }else if(!opts&&type!=="text"&&type!=="date"&&(!raw.trim()||!Number.isFinite(Number(raw))))throw Error(label+" 需要填写数字，单位为 "+(type||"无量纲"));
}
function prepareCalculation(m,i,s){
  const out=Object.create(null);
  for(const f of fieldsFor(m)){
    const [k,,t]=f,raw=s.values[k];
    validField(f,raw);
    if(raw!=="")out[k]=structuredTypes.has(t)?JSON.parse(raw):t==="bool"?raw==="true":raw;
  }
  if(!i){
    if(!out.m1_t||!out.n||!out.a_m)throw Error("请补充货物质量、挂车轴数和相邻轴距。");
    return {...s.extra,...out};
  }
  if(i===1){
    if(!out.road_type||!out.coupling_mode||!out.platform_type)throw Error("请选择弯道类型、牵引方式和车板类型。");
    return {...s.extra,...out};
  }
  const ref=key=>{
    if(!out[key])throw Error("请选择"+(key==="model"?"主":"副")+"吊机型。");
    const [brand,model]=out[key].split(" ");return {brand,model};
  };
  const num=(key,optional=false)=>{
    if(out[key]!=null)return Number(out[key]);
    if(!optional)throw Error("请填写"+fieldsFor(m).find(f=>f[0]===key)[1]+"。");
  };
  if(!out.kind||!out.lift)throw Error("请先选择吊装方式和验算类型。");
  const c={kind:out.kind,payload:num("payload"),rigging:num("rigging"),hook_mass:num("hook_mass",out.kind==="crane.capability")??0,dynamic_factor:num("dynamic_factor")};
  if(c.hook_mass<0||c.rigging<0||c.dynamic_factor<=0)throw Error("请检查吊钩、索具质量和动载系数。");
  const dual=out.lift==="双机抬吊";
  if(c.kind==="crane.select"){
    if(dual)throw Error("双机抬吊请使用能力反查。");
    const result={...s.extra,...c,boom_len:num("boom_len"),radius:num("target_radius"),ratio_limit:num("limit"),machine_mass:num("machine_mass",true),jib_installed:out.jib_installed,region:out.region,fifth_outrigger:out.fifth_outrigger};
    if(out.capacity_table)result.capacity_table=out.capacity_table;
    else result.crane={...ref("model"),config:out.config,boom_len:result.boom_len};
    const keys=["lx","ly","ex","ey","plate_area"];
    if(keys.some(k=>out[k]))result.outrigger=Object.fromEntries(keys.map(k=>[k,num(k)]));
    return result;
  }
  if(!dual&&!out.task_mode)throw Error("请选择最远幅度或指定幅度。");
  const common={...s.extra,...c,mode:dual?"dual":"single",crane:ref("model"),limit:num("limit",true)};
  return dual?{...common,second:ref("second"),left_share:num("left_share"),asynchronism:num("asynchronism")}:
    {...common,config:out.config,target_radius:out.task_mode==="指定幅度"?num("target_radius"):undefined,required_lift_height:num("required_lift_height",true)};
}
function cadValues(i,v){
  const number=key=>Number.isFinite(+v[key])&&v[key]!==""?Number(v[key]):"";
  if(i===0)return {axles:number("n"),rows:v.column_count||"2纵列",pitch:number("a_m"),track:number("b_m"),
    circuit:v.circuit_count==="4回路"?"四点支承":"三点支承",dx:number("xg_mm")/1000,dy:number("yg_mm")/1000,
    length:number("cargo_L"),width:number("cargo_W"),height:number("cargo_H"),gz:number("hg_m"),bed:number("d_m"),
    n1:number("n1"),mode:v.mode};
  if(i===1)return {radius:number("arc_outer_radius")-number("arc_lane_width")/2,road:number("arc_lane_width"),
    length:number("t_length")?number("t_length")+Number(v.tr_length||0)+Number(v.tr_drawbar_length||0):"",
    width:number("c_width"),turn:v.turn_direction,hitch:v.coupling_mode,obstacle:"无障碍物",sweep:140};
  return {lift:v.lift,hook:number("required_lift_height"),mass:number("payload"),height:number("height"),width:number("width"),reach:number("target_radius"),boom:number("boom_len"),auxboom:number("auxboom"),extra:number("extra")};
}
function importNative(data){
  if(!data||typeof data!=="object"||Array.isArray(data))throw Error("请选择有效的原工程文件。");
  if(data.format==="cosco-engineering-2"&&[0,1,2].includes(data.module)){
    const v={...data.values};if(data.module===2&&!v.task_mode)v.task_mode=v.target_radius?"指定幅度":"最远幅度";
    return [data.module,v,data.extra||{},data.name];
  }
  if(data.format==="cosco-preview-1"){
    const v=data.values;
    const mapped=[{m1_t:v.mass,cargo_L:v.length,cargo_W:v.width,cargo_H:v.height,m2_t:v.tare,n:v.axles,a_m:v.pitch,b_m:v.track,d_m:v.bed,hg_m:v.gz,tan_gamma_pct:v.slope,tan_alpha_pct:v.cross,xg_mm:v.dx*1000,yg_mm:v.dy*1000},
      {c_weight_t:v.mass,c_width:v.width,c_height:v.height,arc_outer_radius:+v.radius+(+v.road/2),arc_lane_width:v.road,turn_direction:v.turn,coupling_mode:v.hitch},
      {lift:v.lift,kind:"crane.capability",payload:v.mass,hook_mass:v.weight,rigging:v.rig,target_radius:v.reach,required_lift_height:v.hook,boom_len:v.boom,width:v.width,height:v.height}];
    return [data.module,mapped[data.module],{},data.name+"（旧版部分字段）"];
  }
  if(data.kind==="crane.capability"||data.kind==="crane.select"){
    const named=r=>r?r.brand+" "+r.model:"";
    const {meta,units}=data;
    return [2,{...data,...data.outrigger,model:named(data.crane),second:named(data.second),lift:data.mode==="dual"?"双机抬吊":"单机吊装",
      task_mode:data.target_radius!=null?"指定幅度":"最远幅度",target_radius:data.radius??data.target_radius,config:data.crane?.config??data.config,limit:data.ratio_limit??data.limit},
      {meta,units},meta?.project];
  }
  if(data.m1_t!==undefined||data.format==="wenxing-stability-model"){
    const {schema_version,format,training_case}=data;return [0,data,{schema_version,format,training_case},data.case_name];
  }
  if(data.road_type||data.t_length){
    const hydraulic=data.platform_type?data.platform_type==="液压":data.trailer_type?.includes("液压");
    return [1,{...data,platform_type:data.platform_type||(hydraulic?"液压":"机械"),
      coupling_mode:data.coupling_mode||((hydraulic?data.coupling_type!=="鹅颈":data.trailer_type?.includes("全挂"))?"全挂":"半挂"),
      has_curve_widening:[true,1,"1","true"].includes(data.has_curve_widening)},{}];
  }
  throw Error("请选择 .stab_model、.model、吊装 case.json 或工作台工程文件。");
}
