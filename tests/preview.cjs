const {chromium}=require("playwright"),assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
(async()=>{
 const browser=await chromium.launch({channel:"msedge",headless:true});
 try{
  const p=await browser.newPage({viewport:{width:1440,height:900}}),errors=[];
  p.setDefaultTimeout(4000);
  p.on("pageerror",e=>errors.push(e.message));
  p.on("request",r=>{if(/^https?:/.test(r.url()))errors.push(r.url())});
  await p.goto(require("node:url").pathToFileURL(path.resolve("离线预览.html")).href);
  const $=s=>p.locator(s),click=s=>$(s).click(),task=i=>$(".task").nth(i).click();
  const shot=i=>p.screenshot({path:"build/preview"+i+".png"});
  const open=async file=>{await $("#file").setInputFiles(file);await $("#ok").waitFor();assert.match(await $("#title").innerText(),/^打开/);await click("#ok")};
  async function blank(){
    assert.equal(await $("#drawing > *").count(),0);
    assert(!await $("#drawingTools").isVisible());
    assert(!await $(".zoom").isVisible());
    assert(!await $("#playback").isVisible());
    assert.equal(await p.evaluate(()=>typeof cachedBlocks),"undefined");
    assert.deepEqual(await $(".layout form input,.layout form select").evaluateAll(els=>els.filter(e=>e.value).map(e=>e.id)),[]);
  }
  assert.equal(await $(".task").count(),5);assert.equal(await $("fieldset,#reset").count(),0);
  assert(!await $(".layout").isVisible());await blank();await shot("Start");
  await p.evaluate(()=>{window.loaded=[];sourceForms.forEach((factory,i)=>sourceForms[i]=()=>{window.loaded.push(i);return factory()})});
  await task(2);await blank();assert(await $(".mode-home").isVisible());await shot("LiftStart");
  await click('[data-mode=single]');assert(await $(".load3d-svg").isVisible());
  await shot("Single");await click("#liftHome");await click('[data-mode=dual]');
  assert(await $(".blankPlan").isVisible());await shot("Dual");
  assert.deepEqual(await p.evaluate(()=>window.loaded),[2]);
  await task(0);await blank();await shot(0);assert.equal(await $(".layout fieldset label").count(),115);
  await click("#section1");await $("#in-m1_t").fill("125");
  await click("#section2");await $("#in-n").fill("3");await click("#section3");
  await $("#in-suspension_grid").locator("..").locator("button").click();assert.equal(await $("#gridWrap tbody tr").count(),3);
  for(const cell of await $("#gridWrap select").all())await cell.selectOption("A");
  await shot("Table");await click("#ok");assert.deepEqual(JSON.parse(await $("#in-suspension_grid").inputValue()),["AA","AA","AA"]);
  await $("#job0").fill("回归测试");
  const pending=p.waitForEvent("download");await click("#save");await (await pending).saveAs("build/sample.json");
  await task(1);await blank();assert.equal(await $(".layout fieldset label").count(),67);
  await $("#in-road_type").selectOption("直角弯道");assert(!await $("#in-arc_lane_width").isVisible());
  await $("#in-turn_direction").selectOption("左转");assert(await $("#in-right_W_lturn").isVisible());
  await $("#in-road_type").selectOption("圆弧弯道");assert(!await $("#in-right_W_lturn").isVisible());
  await shot(1);await task(0);assert.equal(await $("#job0").inputValue(),"回归测试");
  assert.deepEqual(await p.evaluate(()=>window.loaded),[2,0,1]);
  await click("#new");await click("#ok");await blank();
  await open("build/sample.json");assert.equal(await $("#in-n").inputValue(),"3");
  await click("#help");await p.keyboard.press("Escape");await click("#exit");await click("#entry");
  assert.equal(await $("#job0").inputValue(),"回归测试");
  for(const [width,height] of [[2560,1369],[1366,720],[1024,768],[768,740]]){
    await p.setViewportSize({width,height});
    for(let i of [0,1,2]){
      await task(i);assert(await $("#desk").evaluate(e=>e.scrollWidth<=e.clientWidth),String(width));
      assert(await $(i===2?"#hoist":"#validate").isVisible());
    }
  }
  assert.deepEqual(errors,[]);console.log("Blank forms, module loading, lift branches, tables, project round trip and sizing passed.");
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
