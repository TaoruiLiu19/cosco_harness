/* Lazily loaded lashing check module. Layout mirrors the original desktop window,
 * rewritten for the workbench shell (no original Qt frontend, no login/password). */
window.coscoLashing = (() => {
  const STYLE = `
.ls-wrap{flex:1;min-height:0;min-width:0;display:flex;flex-direction:column;background:#eef3f9;font-size:13px;color:#163453}
.ls-wrap button{font:inherit;cursor:pointer}
.ls-ribbon{flex:none;display:flex;align-items:center;gap:4px;padding:7px 14px;background:#fff;border-bottom:1px solid #cedbe8;font-size:13px;overflow:auto;scrollbar-width:thin}
.ls-ribbon button{display:inline-flex;align-items:center;gap:6px;min-height:30px;padding:0 10px;border-radius:5px;border:1px solid transparent;background:transparent;color:#26496a;white-space:nowrap}
.ls-ribbon button:hover{background:#edf5ff;color:#005fae}
.ls-ribbon button[disabled]{opacity:.55;cursor:default}
.ls-ribbon .ls-sep{height:19px;border-left:1px solid #d5dfe8;margin:0 7px}
.ls-spacer{flex:1}
.ls-body{flex:1;min-height:0;display:grid;grid-template-columns:minmax(360px,34%) minmax(0,1fr);gap:12px;padding:12px}
.ls-left,.ls-right{min-height:0;min-width:0;display:flex;flex-direction:column;background:#fff;border:1px solid #d9e3ee;border-radius:8px;box-shadow:0 1px 3px #17385908;overflow:hidden}
.ls-tabs{flex:none;display:flex;border-bottom:1px solid #d9e3ee;background:#f8fbfe}
.ls-tabs button{flex:0 0 auto;padding:10px 24px;font-size:14px;font-weight:600;color:#496783;border-bottom:2px solid transparent;background:transparent}
.ls-tabs button[aria-pressed=true]{color:#005fae;border-bottom-color:#005fae;background:#fff}
.ls-pane{flex:1;min-height:0;display:flex;flex-direction:column}
.ls-scroll{flex:1;min-height:0;overflow:auto;padding:10px 12px;scrollbar-width:thin}
.ls-wrap fieldset.ls-group{display:block;grid-template-columns:none;gap:0;min-width:0;border:1px solid #cfdbe8;border-radius:6px;margin:0 0 12px;padding:6px 12px 10px}
.ls-group{border:1px solid #cfdbe8;border-radius:6px;margin:0 0 12px;padding:6px 12px 10px}
.ls-group legend{font-size:13px;font-weight:700;color:#1f4468;padding:0 5px}
.ls-row{display:grid;grid-template-columns:minmax(120px,46%) minmax(0,1fr);align-items:center;gap:8px;padding:4px 0}
.ls-row label{color:#334f6b;font-size:13px}
.ls-wrap input[type=text],.ls-wrap select{width:100%;height:31px;border:1px solid #c5d3e2;border-radius:4px;padding:0 8px;font:13px/1 "Microsoft YaHei UI","Microsoft YaHei",sans-serif;color:#163453;background:#fff;outline:none;box-sizing:border-box}
.ls-wrap input[type=text]:focus,.ls-wrap select:focus{border-color:#137bd2;box-shadow:0 0 0 2px #0079df15}
.ls-lash-wrap{flex:1;min-height:0;display:flex;flex-direction:column;padding:10px 12px;gap:8px}
.ls-table-scroll{flex:1;min-height:120px;overflow:auto;border:1px solid #c8d5e3;border-radius:4px;background:#fff}
.ls-lash-table{width:100%;border-collapse:collapse;table-layout:fixed}
.ls-lash-table th{position:sticky;top:0;z-index:1;background:#f1f6fc;color:#26496a;font-weight:600;font-size:12.5px;padding:6px 3px;border-bottom:1px solid #c8d5e3;border-right:1px solid #e1eaf3}
.ls-lash-table td{border-bottom:1px solid #e6eef6;border-right:1px solid #edf3f9;padding:2px 2px;text-align:center}
.ls-lash-table th:first-child,.ls-lash-table td:first-child{width:34px;color:#7c93aa}
.ls-lash-table input{height:26px!important;border:1px solid transparent!important;text-align:center;padding:0 2px!important;background:transparent;border-radius:3px}
.ls-lash-table input:focus{border-color:#137bd2!important;background:#fff}
.ls-lash-table tr{cursor:pointer}
.ls-lash-table tbody tr:hover{background:#f3f8ff}
.ls-lash-table tbody tr.sel{background:#dbeeff}
.ls-tip{margin:0;color:#5b738a;font-size:12px;line-height:1.65}
.ls-lash-actions{display:flex;gap:8px}
.ls-lash-actions button,.ls-btn{border:1px solid #b8d1ea;background:#fff;color:#0b5fa8;border-radius:5px;min-height:31px;padding:0 14px;font-weight:600}
.ls-lash-actions button:hover,.ls-btn:hover{background:#eaf4ff}
.ls-cta{flex:none;display:flex;gap:10px;padding:9px 12px;border-top:1px solid #d9e3ee;background:#fbfdff}
.ls-cta button{flex:1;min-height:40px;border-radius:6px;border:1px solid transparent;font-size:14px;font-weight:700;color:#fff;background:#0b66b8}
.ls-cta button:hover{background:#075596}
.ls-cta button.ls-export{background:#0f7b63}
.ls-cta button.ls-export:hover{background:#0b6350}
.ls-cta button[disabled]{opacity:.6;cursor:default}
.ls-right-head,.ls-result-head{flex:none;display:flex;align-items:center;gap:10px;padding:10px 14px;border-bottom:1px solid #e2eaf2;font-weight:600;color:#1f405f}
.ls-right-head button{margin-left:auto;min-height:31px;padding:0 14px;border-radius:5px;border:1px solid #b8d1ea;background:#fff;color:#0b5fa8;font-weight:700}
.ls-right-head button:hover{background:#eaf4ff}
.ls-viewer{flex:1 1 44%;min-height:200px;position:relative;margin:10px 14px;border:1px solid #d6e1ec;border-radius:6px;background:#fff;display:flex;align-items:center;justify-content:center;overflow:hidden}
.ls-viewer img{max-width:100%;max-height:100%;object-fit:contain;cursor:zoom-in;display:block}
.ls-viewer-empty{color:#7188a0;font-size:13px;padding:16px;text-align:center}
.ls-result-head{border-top:1px solid #e2eaf2}
.ls-badge{margin-left:auto;min-width:86px;height:29px;border-radius:5px;display:inline-flex;align-items:center;justify-content:center;font-weight:700;font-size:13px;background:#edf1f6;color:#5a7189}
.ls-badge[data-state=ok]{background:#e6f6ec;color:#1e7a46}
.ls-badge[data-state=ng]{background:#fde9e9;color:#b52b2b}
.ls-result{flex:1 1 56%;min-height:140px;overflow:auto;padding:10px 14px 18px;background:#fff;line-height:1.7;scrollbar-width:thin}
.ls-result-empty{color:#7188a0;font-size:13px;padding:10px 0}
.ls-para{min-height:1px}
.ls-para span{line-height:1.7}
.ls-modal{position:absolute;inset:0;z-index:20;background:#0b27401f;display:flex;align-items:center;justify-content:center;padding:24px}
.ls-dialog{width:min(560px,92%);max-height:86%;display:flex;flex-direction:column;background:#fff;border-radius:10px;box-shadow:0 18px 60px #0b274040;overflow:hidden}
.ls-dialog h3{margin:0;padding:13px 18px;font-size:15px;color:#163453;border-bottom:1px solid #e2eaf2}
.ls-dialog .ls-msg{padding:16px 18px;overflow:auto;white-space:pre-wrap;color:#334f6b;line-height:1.7}
.ls-dialog .ls-actions{display:flex;justify-content:flex-end;gap:10px;padding:10px 18px 14px}
.ls-actions button{min-height:33px;padding:0 18px;border-radius:6px;border:1px solid #c5d6e8;background:#fff;color:#294c6c}
.ls-actions button.primary{background:#0065b7;color:#fff;border-color:#0065b7}
.ls-lightbox{position:absolute;inset:0;z-index:30;background:#081c30d9;display:flex;align-items:center;justify-content:center;overflow:hidden;cursor:grab}
.ls-lightbox img{max-width:none;max-height:none;user-select:none;pointer-events:none;transform-origin:center center;background:#fff;border-radius:4px}
.ls-lightbox-close{position:absolute;top:12px;right:16px;z-index:2;width:34px;height:34px;border-radius:50%;border:none;background:#ffffffd9;color:#173a5e;font-size:16px;cursor:pointer}
.ls-lightbox-hint{position:absolute;bottom:12px;left:0;right:0;text-align:center;color:#d8e7f5;font-size:12px;pointer-events:none}
.ls-toast{position:absolute;right:18px;bottom:18px;z-index:15;background:#173a5e;color:#fff;font-size:13px;padding:8px 14px;border-radius:6px;box-shadow:0 4px 16px #081c3040;max-width:70%}
.ls-wrap .hidden{display:none!important}
@media (max-width:1000px){.ls-body{grid-template-columns:320px minmax(0,1fr)}.ls-row{grid-template-columns:1fr}.ls-row label{font-size:12px}}
`;

  const NUM_KEYS = ["mass_t", "cargo_L", "cargo_W", "cargo_H", "cog_H", "x_off", "y_off", "swl_t",
    "trailer_L", "trailer_W", "trailer_H", "axis_count", "axis_spacing"];

  function defaults() {
    return {
      mass_t: "0.0", cargo_L: "0.0", cargo_W: "0.0", cargo_H: "0.0", cog_H: "0.0",
      x_off: "0.0", y_off: "0.0", swl_t: "0.0",
      trailer_L: "0.0", trailer_W: "0.0", trailer_H: "0.0", axis_count: "0.0", axis_spacing: "0.0",
      pad: "干燥的木板", trailer_main: "重型机械挂车", trailer_sub: "单纵列",
      slope_long: "3%", slope_trans: "2%", wind_level: "6级",
      road_condition: "二级公路", transport_distance: "50~200km", speed_limit: "10~30km/h"
    };
  }

  const pad2 = n => String(n).padStart(2, "0");
  function stamp() {
    const d = new Date();
    return `${d.getFullYear()}${pad2(d.getMonth() + 1)}${pad2(d.getDate())}_${pad2(d.getHours())}${pad2(d.getMinutes())}${pad2(d.getSeconds())}`;
  }
  const esc = s => String(s == null ? "" : s).replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;").replaceAll('"', "&quot;");

  async function mount(root, api) {
    root.innerHTML = `<style>${STYLE}</style><div class="ls-wrap" style="position:relative"><div class="extra-loading" style="margin:auto;text-align:center;color:#627991">正在加载绑扎验算…</div></div>`;
    let opts;
    try {
      opts = await api.call("options", {});
      if (opts.error) throw Error(opts.error);
    } catch (e) {
      root.innerHTML = `<style>${STYLE}</style><div class="ls-wrap"><div class="extra-loading" style="margin:auto;text-align:center;color:#b52b2b">绑扎验算模块加载失败：${esc(e.message || e)}</div></div>`;
      return;
    }

    const state = {
      values: defaults(), rows: [], sel: -1, result: null, calcText: "",
      plate: "", modelAtCalc: null, busy: false, fileName: "大件模型"
    };

    const wrap = document.createElement("div");
    wrap.className = "ls-wrap";
    wrap.style.position = "relative";

    const selectHtml = (key, options) => `<select data-key="${key}">${options.map(v => `<option value="${esc(v)}">${esc(v)}</option>`).join("")}</select>`;
    const inputHtml = (key, unit) => `<input type="text" data-key="${key}" autocomplete="off" aria-label="${esc(unit || key)}">`;

    const groups = [
      ["1. 运输环境参数", [
        ["道路纵坡：", selectHtml("slope_long", Array.from({ length: 15 }, (_, i) => `${i + 1}%`))],
        ["道路横坡：", selectHtml("slope_trans", Array.from({ length: 10 }, (_, i) => `${i + 1}%`))],
        ["横风等级：", selectHtml("wind_level", opts.wind_levels)],
        ["道路等级：", selectHtml("road_condition", opts.road_conditions)],
        ["运输距离：", selectHtml("transport_distance", opts.transport_distances)]
      ]],
      ["2.装载货物参数", [
        ["货物重量(t)：", inputHtml("mass_t")],
        ["货物长度(m)：", inputHtml("cargo_L")],
        ["货物宽度(m)：", inputHtml("cargo_W")],
        ["货物高度(m)：", inputHtml("cargo_H")],
        ["重心高度(m)：", inputHtml("cog_H")],
        ["重心X偏移(m)：", inputHtml("x_off")],
        ["重心Y偏移(m)：", inputHtml("y_off")],
        ["货物衬垫：", selectHtml("pad", opts.pads)],
        ["单根绑扎索具SWL(t)：", inputHtml("swl_t")]
      ]],
      ["3.承载挂车参数", [
        ["最高行驶速度：", selectHtml("speed_limit", opts.speed_limits)],
        ["挂车类型：", selectHtml("trailer_main", opts.trailer_mains)],
        ["轴线纵列数：", selectHtml("trailer_sub", opts.trailer_subs)],
        ["挂车长度(m)：", inputHtml("trailer_L")],
        ["挂车宽度(m)：", inputHtml("trailer_W")],
        ["车板上表面离地高度(m)：", inputHtml("trailer_H")],
        ["挂车轴数", inputHtml("axis_count")],
        ["挂车轴距(m)", inputHtml("axis_spacing")]
      ]]
    ];

    wrap.innerHTML = `
      <div class="ls-ribbon">
        <button data-act="new" title="新建空白计算模型">＋ 新建模型</button>
        <button data-act="open" title="打开 .trans_model 模型文件">打开模型</button>
        <button data-act="save" title="保存当前模型">保存</button>
        <button data-act="saveas" title="另存为 .trans_model">另存为</button>
        <span class="ls-sep"></span>
        <button data-act="clear" title="清空验算结果">清空验算结果</button>
        <span class="ls-spacer"></span>
        <button data-act="note" title="查看验算依据说明">验算方法说明</button>
      </div>
      <div class="ls-body">
        <section class="ls-left">
          <div class="ls-tabs">
            <button data-tab="basic" aria-pressed="true">基础信息输入</button>
            <button data-tab="lash" aria-pressed="false">绑扎数据输入</button>
          </div>
          <div class="ls-pane" data-pane="basic">
            <div class="ls-scroll">
              ${groups.map(([title, rows]) => `<fieldset class="ls-group"><legend>${title}</legend>${rows.map(([label, control]) => `<div class="ls-row"><label>${label}</label>${control}</div>`).join("")}</fieldset>`).join("")}
            </div>
          </div>
          <div class="ls-pane" data-pane="lash" hidden>
            <div class="ls-lash-wrap">
              <div class="ls-table-scroll">
                <table class="ls-lash-table">
                  <thead><tr><th>#</th><th>货物X</th><th>货物Y</th><th>货物Z</th><th>挂车X</th><th>挂车Y</th><th>挂车Z</th></tr></thead>
                  <tbody></tbody>
                </table>
              </div>
              <p class="ls-tip">以挂车平板上表面中心点为坐标原点建立三维坐标系。x轴正方向沿车体行进方向的反方向，y轴正方向沿车体行进方向的右侧，z轴正方向垂直于平板上表面向上。</p>
              <div class="ls-lash-actions">
                <button data-act="addRow">新增绑带</button>
                <button data-act="delRow">删除选中行</button>
              </div>
            </div>
          </div>
          <div class="ls-cta">
            <button class="ls-calc" data-act="calc">生成三视图并验算</button>
            <button class="ls-export" data-act="exportWord">一键生成Word报告</button>
          </div>
        </section>
        <section class="ls-right">
          <div class="ls-right-head"><span>工程三视图（点击图片可放大预览）</span><button data-act="savePng">保存三视图</button></div>
          <div class="ls-viewer">
            <div class="ls-viewer-empty">请先执行【生成三视图并验算】</div>
            <img alt="工程三视图" hidden>
          </div>
          <div class="ls-result-head"><span>验算过程及结论</span><span class="ls-badge" data-state="none">未运算</span></div>
          <div class="ls-result"><div class="ls-result-empty">验算结果将显示在这里</div></div>
        </section>
      </div>
      <input type="file" accept=".trans_model,.json" hidden>
      <div class="ls-lightbox" hidden>
        <button class="ls-lightbox-close" title="关闭预览">✕</button>
        <img alt="三视图放大预览">
        <div class="ls-lightbox-hint">滚轮缩放 · 拖拽平移 · 双击或点击右上角关闭</div>
      </div>
    `;
    wrap.insertAdjacentHTML("afterbegin", `<style>${STYLE}</style>`);
    root.replaceChildren(wrap);

    const $ = s => wrap.querySelector(s);
    const $$ = s => [...wrap.querySelectorAll(s)];
    const tbody = $(".ls-lash-table tbody");
    const viewer = $(".ls-viewer");
    const viewerImg = $(".ls-viewer img");
    const resultBox = $(".ls-result");
    const badge = $(".ls-badge");
    const calcBtn = $(".ls-calc");
    const exportBtn = $(".ls-export");
    const fileInput = $('input[type=file]');
    api.toolbar($(".ls-ribbon"));
    let modified=false, revision=0, stale=false, loadedName="";
    function reportStatus(){
      api.status({name:loadedName,file:modified?"未保存":loadedName?"已保存":"",
        status:stale?"参数已修改，请重新验算":state.busy?"正在验算…":state.result?badge.textContent:"未验算",
        done:!!state.result&&state.result.safe});
    }
    function changed(){
      revision++;
      modified=true;
      if(state.result||state.busy){resetResult();stale=true}
      reportStatus();
    }
    wrap.addEventListener("input",e=>{
      if(e.target.matches("input[data-key],.ls-lash-table input"))changed();
    });
    wrap.addEventListener("change",e=>{if(e.target.matches("select[data-key]"))changed()});

    function selectControl(key) { return wrap.querySelector(`select[data-key="${key}"]`); }
    function inputControl(key) { return wrap.querySelector(`input[data-key="${key}"]`); }
    function setSelectValue(key, value) {
      const el = selectControl(key);
      if (!el) return;
      const val = String(value == null || value === "" ? state.values[key] : value);
      if (![...el.options].some(o => o.value === val)) el.add(new Option(val, val));
      el.value = val;
      state.values[key] = val;
    }
    function syncControls() {
      for (const k of NUM_KEYS) { const el = inputControl(k); if (el) el.value = state.values[k] ?? "0.0"; }
      for (const k of ["pad", "trailer_main", "trailer_sub", "slope_long", "slope_trans", "wind_level", "road_condition", "transport_distance", "speed_limit"]) {
        setSelectValue(k, state.values[k]);
      }
    }

    function renderRows() {
      tbody.innerHTML = state.rows.map((row, r) => `<tr data-row="${r}" class="${r === state.sel ? "sel" : ""}">
        <td>${r + 1}</td>${row.map((v, c) => `<td><input type="text" data-col="${c}" value="${esc(v)}" autocomplete="off" aria-label="绑扎点 ${r + 1} 列 ${c + 1}"></td>`).join("")}
      </tr>`).join("");
    }
    tbody.addEventListener("input", e => {
      const inp = e.target.closest("input[data-col]");
      if (!inp) return;
      const r = Number(inp.closest("tr").dataset.row), c = Number(inp.dataset.col);
      state.rows[r][c] = inp.value;
    });
    tbody.addEventListener("click", e => {
      const tr = e.target.closest("tr[data-row]");
      if (!tr) return;
      state.sel = Number(tr.dataset.row);
      $$(".ls-lash-table tbody tr").forEach(x => x.classList.toggle("sel", Number(x.dataset.row) === state.sel));
    });

    // ---- modal / toast / lightbox helpers ----
    function closeOverlay(el) { el?.remove(); }
    function dialog(title, body, buttons) {
      const back = document.createElement("div");
      back.className = "ls-modal";
      const box = document.createElement("div");
      box.className = "ls-dialog";
      const h = document.createElement("h3"); h.textContent = title;
      const msg = document.createElement("div"); msg.className = "ls-msg"; msg.textContent = body || "";
      const acts = document.createElement("div"); acts.className = "ls-actions";
      for (const b of buttons) {
        const btn = document.createElement("button");
        btn.textContent = b.label; if (b.primary) btn.className = "primary";
        btn.onclick = () => { closeOverlay(back); b.onClick?.(); };
        acts.append(btn);
      }
      box.append(h, msg, acts); back.append(box); wrap.append(back);
      return back;
    }
    const alertBox = (title, body) => dialog(title, body, [{ label: "知道了", primary: true }]);
    const confirmBox = (title, body, onOk, okText = "确定") => dialog(title, body, [
      { label: "取消" }, { label: okText, primary: true, onClick: onOk }
    ]);
    let toastTimer;
    function toast(text) {
      wrap.querySelector(".ls-toast")?.remove();
      const t = document.createElement("div"); t.className = "ls-toast"; t.textContent = text;
      wrap.append(t);
      clearTimeout(toastTimer); toastTimer = setTimeout(() => t.remove(), 2600);
    }
    const lightbox = $(".ls-lightbox"), lightImg = $(".ls-lightbox img");
    let lbZoom = 1, lbPan = [0, 0], lbDrag = null;
    function applyLightbox() { lightImg.style.transform = `translate(${lbPan[0]}px,${lbPan[1]}px) scale(${lbZoom})`; }
    function openLightbox() {
      if (!state.plate) return;
      lbZoom = 1; lbPan = [0, 0]; lightImg.src = state.plate; lightbox.hidden = false; applyLightbox();
    }
    function closeLightbox() { lightbox.hidden = true; lightImg.removeAttribute("src"); }
    lightbox.addEventListener("click", e => { if (e.target === lightbox || e.target.classList.contains("ls-lightbox-close")) closeLightbox(); });
    lightbox.addEventListener("dblclick", e => { if (!e.target.classList.contains("ls-lightbox-close")) closeLightbox(); });
    lightbox.addEventListener("wheel", e => {
      e.preventDefault();
      const factor = e.deltaY < 0 ? 1.12 : 1 / 1.12;
      lbZoom = Math.min(8, Math.max(0.2, lbZoom * factor)); applyLightbox();
    }, { passive: false });
    lightbox.addEventListener("pointerdown", e => {
      if (e.target.classList.contains("ls-lightbox-close")) return;
      lbDrag = [e.clientX - lbPan[0], e.clientY - lbPan[1]];
      lightbox.setPointerCapture(e.pointerId);
    });
    lightbox.addEventListener("pointermove", e => { if (lbDrag) { lbPan = [e.clientX - lbDrag[0], e.clientY - lbDrag[1]]; applyLightbox(); } });
    lightbox.addEventListener("lostpointercapture", () => { lbDrag = null; });
    viewer.addEventListener("click", () => openLightbox());

    // ---- state helpers ----
    function resetResult() {
      stale=false;
      state.result = null; state.calcText = ""; state.plate = ""; state.modelAtCalc = null;
      viewerImg.hidden = true; viewerImg.removeAttribute("src");
      $(".ls-viewer-empty").hidden = false;
      badge.dataset.state = "none"; badge.textContent = "未运算";
      resultBox.innerHTML = '<div class="ls-result-empty">验算结果将显示在这里</div>';
    }
    function showResult(res) {
      state.result = res; state.plate = res.plate; state.calcText = res.text || "";
      viewerImg.src = res.plate; viewerImg.hidden = false; $(".ls-viewer-empty").hidden = true;
      badge.dataset.state = res.safe ? "ok" : "ng"; badge.textContent = res.safe ? "合格" : "不合格";
      resultBox.innerHTML = (res.paras || []).map(p => `<div class="ls-para" style="padding-left:${Number(p.margin) || 0}px">${p.html}</div>`).join("");
      resultBox.scrollTop = 0;
    }

    function packModelData() {
      return {
        ...state.values,
        lash_table: state.rows.map(row => row.map(v => String(v)))
      };
    }
    function unpackModelData(d) {
      const vals = defaults();
      for (const k of NUM_KEYS) if (d[k] !== undefined && d[k] !== null) vals[k] = String(d[k]);
      vals.pad = d.pad ?? vals.pad;
      vals.trailer_main = d.trailer_main ?? vals.trailer_main;
      vals.trailer_sub = d.trailer_sub ?? vals.trailer_sub;
      vals.slope_long = d.slope_long ?? vals.slope_long;
      vals.slope_trans = d.slope_trans ?? vals.slope_trans;
      vals.wind_level = d.wind_level ?? vals.wind_level;
      vals.road_condition = d.road_condition ?? vals.road_condition;
      vals.transport_distance = d.transport_distance ?? vals.transport_distance;
      vals.speed_limit = d.speed_limit ?? vals.speed_limit;
      state.values = vals;
      state.rows = Array.isArray(d.lash_table) ? d.lash_table.map(r => (Array.isArray(r) ? r.slice(0, 6).map(v => String(v)) : [])) : [];
      state.sel = -1;
      syncControls(); renderRows(); resetResult();
    }

    // ---- form events ----
    wrap.querySelectorAll("select[data-key]").forEach(el => el.addEventListener("change", () => { state.values[el.dataset.key] = el.value; }));
    wrap.querySelectorAll("input[type=text][data-key]").forEach(el => el.addEventListener("input", () => { state.values[el.dataset.key] = el.value; }));
    $$(".ls-tabs button").forEach(b => b.onclick = () => {
      $$(".ls-tabs button").forEach(x => x.setAttribute("aria-pressed", String(x === b)));
      $$(".ls-pane").forEach(p => p.hidden = p.dataset.pane !== b.dataset.tab);
    });

    function collectForCalc() {
      const calc = {};
      let err = "";
      const labels = [["货物重量(t)", "mass_t"], ["货物长度(m)", "cargo_L"], ["货物宽度(m)", "cargo_W"], ["货物高度(m)", "cargo_H"],
        ["重心高度(m)", "cog_H"], ["重心X偏移(m)", "x_off"], ["重心Y偏移(m)", "y_off"], ["单根绑扎索具SWL(t)", "swl_t"],
        ["挂车长度(m)", "trailer_L"], ["挂车宽度(m)", "trailer_W"], ["车板上表面离地高度(m)", "trailer_H"],
        ["挂车轴数", "axis_count"], ["挂车轴距(m)", "axis_spacing"]];
      for (const [name, key] of labels) {
        const text = String(state.values[key] ?? "").trim();
        if (text === "") { err += `【${name}】输入框为空\n`; continue; }
        const n = Number(text);
        if (!Number.isFinite(n)) { err += `【${name}】输入内容不是有效数字：${text}\n`; continue; }
        calc[key] = n;
      }
      for (const [name, key] of [["货物重量(t)", "mass_t"], ["货物长度(m)", "cargo_L"], ["货物宽度(m)", "cargo_W"],
        ["货物高度(m)", "cargo_H"], ["挂车长度(m)", "trailer_L"], ["挂车宽度(m)", "trailer_W"], ["车板上表面离地高度(m)", "trailer_H"]]) {
        const v = calc[key];
        if (v !== undefined && v <= 0) err += `【${name}】必须为正数，当前为 ${v}\n`;
      }
      const ax = calc.axis_count;
      if (ax !== undefined && (ax <= 0 || ax !== Math.trunc(ax))) err += `【挂车轴数】必须是正整数，当前为 ${ax}\n`;
      if (err) return { err: "以下参数填写有误，请修正：\n" + err };
      const points = [];
      for (const row of state.rows) {
        if (row.length !== 6) continue;
        const nums = row.map(v => Number(String(v).trim()));
        if (nums.every(Number.isFinite)) points.push(row.map(v => String(v).trim()));
      }
      if (!points.length) return { err: "请至少添加一组绑扎三维坐标！", warn: true };
      const model = {
        ...state.values,
        lash_table: points
      };
      return { model };
    }

    async function runCalc() {
      if (state.busy) return;
      const { model, err, warn } = collectForCalc();
      if (err) return alertBox(warn ? "提示" : "输入错误", err);
      const started=revision;
      state.busy = true; reportStatus(); calcBtn.disabled = true; calcBtn.textContent = "正在生成三视图并验算…";
      try {
        const res = await api.call("calculate", { model });
        if (res.error) throw Error(res.error);
        if(started!==revision)return;
        stale=false;
        state.modelAtCalc = model;
        showResult(res);
      } catch (e) {
        alertBox("运行异常", String(e.message || e));
      } finally {
        state.busy = false; reportStatus(); calcBtn.disabled = false; calcBtn.textContent = "生成三视图并验算";
      }
    }
    calcBtn.onclick = runCalc;

    async function savePng() {
      if (!state.plate || !state.modelAtCalc) return alertBox("提示", "请先点击【生成三视图并验算】生成三视图！");
      try {
        const res = await api.call("export_png", { model: state.modelAtCalc });
        if (res.error) throw Error(res.error);
        api.save(`三视图_${stamp()}.png`, res.content);
        toast("三视图已生成，请在保存对话框中选择保存位置。");
      } catch (e) { alertBox("保存失败", "三视图保存失败：" + (e.message || e)); }
    }
    async function exportWord() {
      if (!state.result || !state.modelAtCalc) return alertBox("提示", "请先执行验算生成计算结果！");
      if (!state.plate) return alertBox("提示", "未生成三视图，请先点击【生成三视图并验算】！");
      exportBtn.disabled = true; const label = exportBtn.textContent; exportBtn.textContent = "正在生成 Word 报告…";
      try {
        const res = await api.call("export_report", { model: state.modelAtCalc, calc_text: state.calcText });
        if (res.error) throw Error(res.error);
        api.save(`大件运输验算报告_${stamp()}.docx`, res.content);
        toast("Word 报告已生成，请在保存对话框中选择保存位置。");
      } catch (e) { alertBox("Word生成失败", String(e.message || e)); }
      finally { exportBtn.disabled = false; exportBtn.textContent = label; }
    }

    async function saveModelAs() {
      const data = packModelData();
      const saved=revision;
      const file=await api.saveModel("大件模型.trans_model", JSON.stringify(data, null, 2));
      if(file&&saved===revision){loadedName=file;modified=false;reportStatus();toast("模型已保存")}
    }
    fileInput.addEventListener("change", async () => {
      const file = fileInput.files[0]; fileInput.value = "";
      if (!file) return;
      try {
        const d = JSON.parse((await file.text()).replace(/^\uFEFF/, ""));
        if (!d || typeof d !== "object" || Array.isArray(d)) throw Error("文件内容不是有效的模型对象。");
        unpackModelData(d);
        state.fileName = file.name.replace(/\.(trans_model|json)$/i, "") || "大件模型";
        revision++;loadedName=file.name;modified=false;reportStatus();
        toast("模型加载完成：" + file.name);
      } catch (e) { alertBox("读取失败", "文件损坏或格式错误：" + (e.message || e)); }
    });

    wrap.querySelector(".ls-ribbon").addEventListener("click", e => {
      const btn = e.target.closest("button[data-act]"); if (!btn) return;
      switch (btn.dataset.act) {
        case "new":
          confirmBox("提示", "将新建空白计算模型，请先保存当前需要保留的参数。", () => {
            state.values = defaults(); state.rows = []; state.sel = -1; state.fileName = "大件模型";
            syncControls(); renderRows(); resetResult(); revision++;loadedName="";modified=false;reportStatus(); toast("已新建空白计算模型");
          }, "新建");
          break;
        case "open": fileInput.click(); break;
        case "save": saveModelAs(); break;
        case "saveas": saveModelAs(); break;
        case "clear":
          resetResult(); revision++;reportStatus(); toast("已清空验算结果");
          break;
        case "note":
          alertBox("验算方法说明", opts.acceptance || "执行 T/APD 0010—2024《公路大件运输加固计算方法》。");
          break;
      }
    });
    wrap.querySelector(".ls-lash-actions").addEventListener("click", e => {
      const btn = e.target.closest("button[data-act]"); if (!btn) return;
      if (btn.dataset.act === "addRow") {
        state.rows.push(["0.0", "0.0", "0.0", "0.0", "0.0", "0.0"]);
        state.sel = state.rows.length - 1;
        renderRows();changed();
        const sc = $(".ls-table-scroll"); sc.scrollTop = sc.scrollHeight;
      } else if (btn.dataset.act === "delRow") {
        if (state.sel < 0 || !state.rows[state.sel]) return alertBox("提示", "请先在表格中选择要删除的行。");
        state.rows.splice(state.sel, 1); state.sel = -1; renderRows();changed();
      }
    });
    $('[data-act="savePng"]').onclick = savePng;
    exportBtn.onclick = exportWord;

    syncControls(); renderRows(); resetResult();reportStatus();
  }

  return { mount };
})();
