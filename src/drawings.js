// CAD preview in sheet coordinates. No calculation results are inferred from the drawings.
function drawing(index,v,view,annotate,position){
  const black="#171717",blue="#1027d8",red="#db2020",gray="#899097",green="#008c3c";
  let incomplete=false, outsidePreview=false;
  const n=(key,low,high,fallback)=>{
    if(v[key]===""||!Number.isFinite(+v[key])){incomplete=true;return fallback}
    if(+v[key]<low||+v[key]>high)outsidePreview=true;
    return Math.max(low,Math.min(high,+v[key]));
  };
  const repeat=(count,fn)=>Array.from({length:count},(_,i)=>fn(i)).join("");
  const path=(d,c=black,w=1,fill="none",dash="")=>`<path d="${d}" stroke="${c}" stroke-width="${w}" fill="${fill}" ${dash?'stroke-dasharray="'+dash+'"':""}/>`;
  const rect=(x,y,w,h,c=black,weight=1,fill="none")=>path(`M${x} ${y}h${w}v${h}h-${w}Z`,c,weight,fill);
  const circle=(x,y,r,c=black,w=1,fill="none")=>`<circle cx="${x}" cy="${y}" r="${r}" stroke="${c}" stroke-width="${w}" fill="${fill}"/>`;
  const group=(transform,body)=>`<g transform="${transform}">${body}</g>`;
  const at=(x,y,body,angle=0)=>group(`translate(${x} ${y}) rotate(${angle})`,body);
  const text=(x,y,label,c=black,size=15,align="middle",halo=false)=>`<text x="${x}" y="${y}" fill="${c}" font-size="${size}" text-anchor="${align}" ${halo?'paint-order="stroke" stroke="white" stroke-width="4"':""}>${label}</text>`;
  const cross=(x,y,r)=>at(x,y,path(`M-${r} 0H${r}M0 -${r}V${r}`,red,1.3)+circle(0,0,r*.56,red,1.2));
  // Witness lines terminate beyond the dimension line. Stability uses architectural ticks.
  function dim(x,y,len,offset,label,color=blue,angle=0,tick=false){
    if(!annotate||len<=0)return "";
    const end=offset+Math.sign(offset)*7;
    const marks=tick?path(`M-5 5l10 -10M${len-5} 5l10 -10`,color,1.4):
      path(`M0 0l9 -2.7v5.4zM${len} 0l-9 -2.7v5.4z`,color,.6,color);
    return at(x,y,path(`M0 0V${end}M${len} 0V${end}`,color,.85)+at(0,offset,
      path(`M-2 0H${len+2}`,color,1)+marks+text(len/2,-7,label,color,15,"middle",true)),angle);
  }
  let W=1200,H=564;
  const frame=()=>rect(9,9,W-18,H-18,black,1.1)+rect(19,19,W-38,H-38,black,.85);
  function stability(){
    const count=Math.round(n("axles",2,24,12)),rows=Number(v.rows[0]),pitch=n("pitch",.1,15,1.5);
    const span=(count-1)*pitch,track=n("track",.1,15,1.78),four=v.circuit==="四点支承";
    let body=frame();
    if(view===0){
      const scale=Math.min(908/span,164/track),left=560-span*scale/2,right=560+span*scale/2;
      const top=212-track*scale/2,bottom=424-top,step=scale*pitch;
      const r=Math.min(7.5,step*.17,scale*track/(rows-1)*.29);
      const split=Math.max(1,Math.min(count-1,Math.round(count*(four?.5:2/3))));
      const color={A:"#ec1717",B:"#172fe1",C:"#1e6e86",D:"#534291"};
      const points={};
      body+=rect(left-20,top-13,right-left+40,bottom-top+26,black,1.5)+
        path(`M${left-26} 212H${right+26}`,gray,.85);
      for(let i=0;i<count;i++){
        const x=left+i*step;
        body+=path(`M${x} ${top-10}V${bottom+10}`,gray,.85);
        for(let j=0;j<rows;j++){
          const y=top+j*(bottom-top)/(rows-1);
          const key=i<split?(j<rows/2?"C":"B"):(four&&j<rows/2?"D":"A"),c=color[key];
          (points[key]??=[]).push([x,y]);
          const symbol=key==="A"?circle(0,0,2.2,c):key==="D"?path("M-4 0L0 -4L4 0L0 4Z",c):
            at(0,0,path("M-4.2 0H4.2M0 -4.2V4.2",c),key==="C"?45:0);
          body+=group(`translate(${x} ${y}) scale(${r/7.5})`,circle(0,0,7.5,c,1.15,"white")+symbol);
        }
      }
      const centers=Object.keys(color).filter(k=>points[k]).map(k=>{
        const p=points[k];
        return [p.reduce((a,b)=>a+b[0],0)/p.length,p.reduce((a,b)=>a+b[1],0)/p.length,k];
      });
      body+=path("M"+centers.map(([x,y])=>x+","+y).join("L")+"Z",black,1.35)+
        centers.map(([x,y,k])=>circle(x,y,4.2,black,1.2,"white")+text(x+(x<560?-20:20),y+5,k,black,17,"middle",true)).join("");
      const gx=560-n("dx",-20,20,0)*scale,gy=212-n("dy",-8,8,0)*scale;
      if(gx>40&&gx<1150&&gy>48&&gy<360)body+=cross(gx,gy,11)+text(gx+13,gy+21,"重心",black,14,"start",true);
      body+=text(left-20,bottom+39,"车头",black,16,"start")+text(right+20,bottom+39,"车尾",black,16,"end")+
        dim(left,top,right-left,-77,Math.round(span*1000),blue,0,true)+
        (count>2?dim(left,top,step,-37,Math.round(pitch*1000),blue,0,true):"")+
        dim(right,bottom,bottom-top,55,Math.round(track*1000),blue,-90,true);
    }else{
      const side=view===1,L=n("length",1,100,18),w=n(side?"height":"width",.5,20,4);
      const scale=Math.min(924/Math.max(L,span+pitch),185/(w+(side?1.8:0)));
      const left=570-L*scale/2,deck=side?293:210+w*scale/2,top=deck-w*scale;
      const bedLeft=570-(span+pitch)*scale/2;
      body+=rect(left,top,L*scale,w*scale,black,1.7)+path(`M${left} ${top}L${left+L*scale} ${deck}M${left} ${deck}L${left+L*scale} ${top}`,gray,.8)+
        path(`M570 ${top-23}V${deck+15}`,red,1,"none","15 5 3 5")+
        dim(left,top,L*scale,-42,Math.round(L*1000),blue,0,true)+dim(left,deck,w*scale,-42,Math.round(w*1000),blue,-90,true);
      const level=side?deck+scale*n("bed",.5,2,1.2):210;
      if(side)body+=rect(bedLeft,deck,(span+pitch)*scale,scale*.25)+path(`M62 ${level}H1120`)+
        dim(570+(span+pitch)*scale/2,level,level-deck,51,Math.round(n("bed",.5,2,1.2)*1000),blue,-90,true);
      else body+=rect(bedLeft,level-track*scale/2,(span+pitch)*scale,track*scale,black,1.3);
      body+=repeat(count,i=>{
        const x=570+(i-(count-1)/2)*pitch*scale,rad=Math.min(.45,pitch*.43,n("bed",.5,2,1.2)*.38)*scale;
        return side?path(`M${x} ${deck}V${level-rad}`)+circle(x,level-rad,rad,black,1.3,"white")+circle(x,level-rad,rad*.4):
          path(`M${x} ${level-track*scale/2}v${track*scale}`,gray);
      })+cross(570-n("dx",-20,20,0)*scale,side?deck-n("gz",0,w,2)*scale:210-n("dy",-8,8,0)*scale,11);
    }
    body+=path("M19 400H1181M848 400V545M848 473H1181")+
      text(36,430,"说明",black,17,"start")+
      text(36,459,view===0?"圆点：A 回路　　十字：B 回路　　斜十字：C 回路"+(four?"　　菱形：D 回路":""):"黑色实线为外轮廓，红色十字为输入重心位置。",black,14,"start")+
      text(36,487,"尺寸单位：mm　　轴线及纵列按输入参数布置。",black,14,"start")+
      text(36,516,"悬架编组与外框仅供预览，未经验算，不可用于施工。",black,14,"start")+
      text(867,445,["液压支承编点图","运输侧视图","装载平面图"][view],black,20,"start")+
      text(867,500,`轴数：${count}　　轴距：${Math.round(pitch*1000)} mm`,black,14,"start")+
      text(867,527,`${rows} 纵列　外侧纵列距：${Math.round(track*1000)} mm`,black,14,"start");
    return body;
  }

  function bend(){
    W=1120;H=756;
    const R=n("radius",6,200,24),road=n("road",2,40,11),inside=R-road/2,outside=R+road/2;
    const L=n("length",5,50,20),width=n("width",1,10,3.6),deck=L*.6,tractor=L*.34,gap=L*.06;
    const theta=n("sweep",40,160,130)*Math.PI/180,run=Math.max(22,L*1.22),mirror=v.turn==="右转"?-1:1;
    const leftEdge=Math.min(0,Math.cos(theta)*(theta>Math.PI/2?outside:inside)-run*Math.sin(theta));
    const s=Math.min(809/(outside-leftEdge),550/(outside+run));
    const cx=560-mirror*((outside+leftEdge)*s/2+46),cy=84+outside*s;
    const X=x=>cx+mirror*x*s,Y=y=>cy+y*s;
    const line=(r,back=false)=>{
      const a=`${r},${run}`,b=`${r},0`,c=`${r*Math.cos(theta)},${-r*Math.sin(theta)}`;
      const d=`${r*Math.cos(theta)-run*Math.sin(theta)},${-r*Math.sin(theta)-run*Math.cos(theta)}`;
      return back?`${d}L${c}A${r} ${r} 0 0 1 ${b}L${a}`:`${a}L${b}A${r} ${r} 0 0 0 ${c}L${d}`;
    };
    let body=rect(48,36,1038,637,"#afbbc7",.95)+text(562,25,"大件运输弯道通过性检验图",black,20);
    if(inside<=0)return body+text(560,352,"中心线半径应大于道路半宽",red,18);
    const colors={rails:"#b6c3ce",rear_crossmember:"#b6c3ce",ballast:"#d8e2ea",cab:"white",roof:"#e6eef5",bumper:"#b6c3ce",windshield:"#8baac4",wheels:"#3f4d59"};
    const head=getCadBlocks().tractor.map(([part,d])=>path(d,black,.08,colors[part])).join("");
    const blueDim="#0d47a1",outline="#2e9e44",tread=Math.min(3,width*.86);
    const trailer=rect(-deck/2,-tread/2,deck,tread,black,.14,"white")+
      repeat(2,i=>path(`M${-deck/2} ${(i?1:-1)*tread*.37}h${deck}`,"#607890",.075))+
      rect(-deck*.41,-width/2,deck*.82,width,outline,.14)+
      repeat(3,i=>at((i-1)*deck*.43,0,path(`M0 ${-tread*.57}v${tread*1.14}`,"#807095",.11)+
        repeat(8,j=>rect(-.46,(j-3.85)*tread/8,.92,tread*.08,"#2c445d",.063,"#dbe5eb"))))+
      circle(0,0,.23,black,.12,"white");
    const distance=2*run+theta*R;
    function pose(t){
      const d=t*(distance-L)+deck/2-run,a=Math.min(theta,Math.max(0,d/R));
      const ext=d-a*R;
      const x=R*Math.cos(a)-ext*Math.sin(a),y=-R*Math.sin(a)-ext*Math.cos(a);
      const turn=Math.min(.55,(deck/2+gap+tractor/2)/R)*Math.max(0,Math.min(1,(d+deck)/deck,(theta*R-d)/deck));
      const link=v.hitch==="半挂"?path(`M${deck/2-.45} -.35h${gap+.9}v.7h-${gap+.9}Z`,black,.12,"#f6fbff"):
        path(`M${deck/2} -1.1l${gap} 1.1 -${gap} 1.1Z`,black,.13,"white");
      const coupling=at(deck/2+gap,0,group(`scale(${tractor/6.8} 1)`,head),-turn*180/Math.PI);
      return at(x,y,trailer+link+coupling,-90-a*180/Math.PI);
    }
    let drawing=path("M"+line(outside)+"L"+line(inside,true)+"Z",black,2/s)+
      path("M"+line(R),"#8995a1",1/s,"none",`${2/s} ${3/s}`);
    if(view===0)for(const r of [R-width/2,R+width/2]){
      drawing+=path("M"+line(r),"#4d8dd0",1.25/s,"none",`${7/s} ${4/s}`);
    }
    for(const a of [.28,.76]){
      const phi=theta*a;
      drawing+=path(`M0 0L${outside*Math.cos(phi)} ${-outside*Math.sin(phi)}`,"#8952ee",1/s,"none",`${8/s} ${4/s}`);
    }
    if(v.obstacle!=="无障碍物"){
      const off=outside+n("gap",0,10,1);
      drawing+=v.obstacle==="立柱"?circle(off,run/2,.55,red,.13):rect(off,run*.15,.4,run*.6,red,.1);
    }
    const spacing=(L+1)/(distance-L);
    const frames=view===0?(spacing<.245?[0,.25,.5,.75,1]:[0,.5,1]):[];
    for(const p of frames)if(Math.abs(p-position)>spacing)drawing+=pose(p);
    drawing+=pose(position);
    body+=group(`translate(${cx} ${cy}) scale(${mirror*s} ${s})`,drawing)+cross(cx,cy,15);
    for(let k=-10;k<=10;k++){
      const x=X(k*10),y=Y(k*10);
      if(x>56&&x<1078)body+=path(`M${x} 673v5`,gray)+text(x,692,mirror*k*10,"#718193",12);
      if(y>48&&y<670)body+=path(`M48 ${y}h-5`,gray)+text(39,y+4,-k*10,"#718193",12,"end");
    }
    body+=text(1101,692,"X (m)","#576579",12)+at(12,338,text(0,0,"Y (m)","#576579",12),-90);
    if(annotate){
      if(view===0 && (position>spacing||position<.005)){
        const edge=X(R+width/2),lineY=Y(run);
        body+=dim(edge,lineY,deck*s,mirror*64,"板长 "+deck.toFixed(2),blueDim,-90)+
          dim(edge,lineY,L*s,mirror*102,"车组 "+L.toFixed(2),blueDim,-90);
      }
      body+=text(cx,cy-17,"O",red,15)+
        text(X(inside*.45),Y(-inside*.47),"道路内缘 R = "+inside.toFixed(2),blueDim,15,"middle",true)+
        text(X(outside+2),Y(-outside*.56),"道路外缘 R = "+outside.toFixed(2),blueDim,15,"middle",true)+
        dim(Math.min(X(inside),X(outside)),Y(run),road*s,22,"路宽 "+road.toFixed(2)+" m",blueDim);
    }
    const legend=[["道路边界",black],["货物轮廓",outline],["车组走线示意","#4d8dd0"],["尺寸标注",blueDim],["转向中心",red]];
    return body+rect(157,707,806,37,"#56616b")+
      legend.map(([name,c],i)=>at(180+i*159,726,path("M0 0H36",c,1.65,"none",i===2?"6 3":"")+text(46,5,name,black,14,"start"))).join("");
  }

  function elevation(){
    W=1200;H=824;
    const dual=v.lift==="双机抬吊",loadW=n("width",.5,22,5),loadH=n("height",.5,20,3),hook=n("hook",1,100,18);
    const crane=(key,arm,side)=>{
      const R=n(key,1,150,15),L=n(arm,1,200,40);
      const rise=Math.sqrt(Math.max(0,L*L-R*R)),angle=Math.atan2(rise,R);
      return {R,L,angle,rise,side};
    };
    const main=crane("reach","boom",1),aux=dual?crane("extra","auxboom",-1):null;
    const cranes=dual?[main,aux]:[main];
    const ground=645,highest=Math.max(...cranes.map(c=>c.rise+4.7),hook+4);
    const factor=Math.min(538/highest,(dual?920:776)/(main.R+11+(dual?loadW+aux.R+11:loadW/2)));
    const center=dual?585+(aux.R-main.R)*factor/2:580-(main.R+10-loadW/2)*factor/2;
    const hooks=ground-hook*factor,loadTop=hooks+(dual?2:loadW*.55)*factor,loadX=center-loadW*factor/2;
    let body=frame()+path("M19 690H1181M808 690V805M808 746H1181M1000 746V805")+
      text(40,721,"说明",black,17,"start")+text(40,751,"1.  尺寸单位为 m。底盘、吊物外廓及吊索仅作布置示意。",black,14,"start")+
      text(40,780,"2.  未查询设备性能表，未校核起重能力、吊钩净空及地基承载力。",black,14,"start")+
      text(830,726,dual?"双机抬吊立面图":"吊装立面图",black,21,"start")+
      text(830,780,"中远海运",black,16,"start")+text(1024,780,"工况预览",black,15,"start");
    body+=repeat(8,i=>text(90+145*i,37,String(i+1),green,12)+path(`M${19+i*145} 19v23`,gray,.7))+
      repeat(5,i=>text(34,100+i*133,"EDCBA"[i],green,12)+text(1163,100+i*133,"EDCBA"[i],green,12));
    if(cranes.some(c=>c.L<=c.R||c.rise+4.7<hook+3)||loadTop+loadH*factor>ground){
      return body+text(590,338,"按当前输入无法布置吊臂、吊钩和吊物",black,22)+text(590,380,"请调整臂长、工作幅度、钩高或吊物高度",gray,16);
    }
    body+=path("M55 645H1140",black,1.3);
    for(const {R,L,angle,rise,side} of cranes){
      const pin=center+side*(dual?loadW*.4:0)*factor;
      const origin=pin+side*R*factor,foot=ground-4.7*factor,tip=foot-rise*factor;
      const scale=factor;
      const carrier=getCadBlocks().carrier.map(([layer,p])=>{
        const [c,w]=layer==="THIN"?["#777",.78]:[black,1.25];
        return typeof p==="string"?path(p,c,w/scale):circle(...p,c,w/scale);
      }).join("");
      const stops=[0,.30,.52,.72,.88,1];
      const boom=repeat(5,i=>{
        const x=stops[i]*L,l=(stops[i+1]-stops[i])*L,half=.8-i*.115;
        return rect(x,-half,l,half*2,black,1.1/scale,"white")+
          rect(x+l-.26,-half-.045,.26,half*2+.09,"#717171",.8/scale);
      })+circle(0,0,.38,black,1.3/scale,"white")+circle(L,0,.52,black,1.15/scale,"white");
      const ram=path(`M-.07 -2.03L${R*.28} ${-4.7-rise*.28}`,"#aaa",.19)+
        path(`M-.07 -2.03L${R*.28} ${-4.7-rise*.28}`,"white",.09);
      body+=group(`translate(${origin} ${ground}) scale(${-side*scale} ${scale})`,
        ram+carrier+at(0,-4.7,boom,-angle*180/Math.PI));
      const hookWidth=.45*scale;
      body+=path(`M${pin-.22*scale} ${tip}V${hooks-2.8*scale}M${pin+.22*scale} ${tip}V${hooks-2.8*scale}`,black,1.3)+
        rect(pin-hookWidth,hooks-2.8*scale,2*hookWidth,2.4*scale,black,1.2)+circle(pin,hooks-1.95*scale,.28*scale)+
        path(`M${pin} ${hooks-.4*scale}v${.28*scale}a${.2*scale} ${.2*scale} 0 1 0 ${.2*scale} ${.2*scale}`,black,1.25);
      if(annotate){
        body+=dim(Math.min(pin,origin),ground,R*scale,29,"R="+R.toFixed(2),green)+
          (side===1?dim(pin,tip,L*scale,-32,"L="+L.toFixed(2),green,angle*180/Math.PI):
            dim(origin,foot,L*scale,-32,"L="+L.toFixed(2),green,-angle*180/Math.PI))+
          text(origin-side*52,foot-13,(angle*180/Math.PI).toFixed(1)+"°",green,14,"middle",true)+
          path(`M${origin} ${foot}V${ground+10}`,red,.9,"none","10 4 2 4");
      }
    }
    const x2=loadX+loadW*factor;
    body+=path(dual?`M${center-loadW*.4*factor} ${hooks}V${loadTop}M${center+loadW*.4*factor} ${hooks}V${loadTop}`:
      `M${loadX} ${loadTop}L${center} ${hooks}L${x2} ${loadTop}`,"#aa1414",1.8)+
      rect(loadX,loadTop,loadW*factor,loadH*factor,black,1.35)+
      path(`M${loadX} ${loadTop}l${loadW*factor} ${loadH*factor}M${x2} ${loadTop}l-${loadW*factor} ${loadH*factor}`,"#aaa",.8)+
      text(center,loadTop+loadH*factor/2+5,(v.mass||"—")+" t",black,14,"middle",true)+
      dim(loadX,loadTop+loadH*factor,loadW*factor,20,"B="+loadW.toFixed(2),green)+
      dim(dual?104:loadX,ground,hook*factor,dual?-28:-48,"H="+hook.toFixed(2),green,-90);
    if(!dual){
      const bottom=loadTop+loadH*factor;
      body+=dim(loadX,ground,highest*factor,-158,"H₀="+highest.toFixed(2),green,-90)+
        dim(loadX,bottom,loadH*factor,-95,"h="+loadH.toFixed(2),green,-90)+
        dim(loadX,ground,ground-bottom,-95,"h₁="+((ground-bottom)/factor).toFixed(2),green,-90)+
        dim(center+main.R*factor+10*factor,ground,4.7*factor,38,"E=4.70",green,-90);
    }
    const info=[["工作幅度 R",main.R+" m"],["主臂长度 L",main.L+" m"],["要求钩高 H",hook+" m"],["吊物质量",(v.mass||"—")+" t"]];
    return body+rect(894,55,252,155,black,.95,"white")+text(907,78,"吊装工况参数",black,16,"start")+
      info.map(([key,val],i)=>at(894,89+i*30,path("M0 0h252M139 0v30","#8d8d8d",.7)+text(12,21,key,black,14,"start")+text(151,21,val,black,14,"start"))).join("");
  }
  let content=[stability,bend,elevation][index]();
  if(incomplete||outsidePreview)content=frame()+text(W/2,H/2,
    incomplete?"请补全当前视图的尺寸参数":"当前参数超出图纸预览范围",gray,21);
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="工程图纸预览" font-family="Arial,Microsoft YaHei,sans-serif" stroke-linejoin="round">${rect(0,0,W,H,"none",0,"white")}${content}</svg>`;
}
