/* Lazily loaded road survey module. HTML/CSS rewrite of the original desktop layout;
 * no original Qt frontend is used, and login/logout are intentionally omitted. */
window.coscoSurvey = (() => {
  const STYLE = `
.sv-wrap{flex:1;min-height:0;min-width:0;display:flex;flex-direction:column;background:#f3f6fb;color:#1f2937;font-size:13px;position:relative}
.sv-wrap button{font:inherit;cursor:pointer}
.sv-topbar{flex:none;height:58px;display:flex;align-items:center;gap:8px;padding:0 18px;background:linear-gradient(135deg,#005fae,#006cb9);color:#fff;box-shadow:0 2px 8px #1e3a8a26}
.sv-titlebox{display:flex;flex-direction:column;gap:1px;margin-right:8px;min-width:0}
.sv-apptitle{font-size:17px;font-weight:600;line-height:1.25;white-space:nowrap}
.sv-appsub{font-size:11px;color:#d6e4ff;line-height:1.2;white-space:nowrap}
.sv-tool{border:none;background:#ffffff24;color:#fff;border-radius:7px;padding:7px 16px;font-weight:500;white-space:nowrap;min-height:32px}
.sv-tool:hover{background:#ffffff42}
.sv-tool[disabled]{color:#b9ccf7;background:transparent;cursor:default}
.sv-tool.sv-more{background:transparent;border:1px solid #ffffff55}
.sv-spacer{flex:1}
.sv-moredrop{position:relative}
.sv-menu{position:absolute;right:0;top:38px;z-index:40;min-width:248px;background:#fff;color:#1f2937;border:1px solid #dce5f1;border-radius:8px;box-shadow:0 12px 34px #0f2a5c33;padding:6px;display:flex;flex-direction:column}
.sv-menu button{display:flex;align-items:center;justify-content:space-between;gap:16px;text-align:left;border:none;background:transparent;color:#1f2937;border-radius:6px;padding:8px 10px;font-size:13px;white-space:nowrap}
.sv-menu button:hover{background:#e4edfb;color:#005fae}
.sv-menu .sv-menu-sep{height:1px;background:#e3e9f2;margin:5px 4px}
.sv-menu .sv-check::after{content:"";width:14px;height:14px;border:1px solid #9fb4cc;border-radius:3px;display:inline-block;flex:none}
.sv-menu .sv-check.on::after{background:#005fae;border-color:#005fae;box-shadow:inset 0 0 0 2px #fff}
.sv-body{flex:1;min-height:0;display:flex}
.sv-side{width:232px;flex:none;background:#fff;border-right:1px solid #e3e9f2;padding:8px 10px;display:flex;flex-direction:column;gap:3px;overflow:auto}
.sv-sectlbl{font-size:11.5px;font-weight:600;letter-spacing:1px;color:#94a3b8;margin-top:4px}
.sv-sectlbl:first-child{margin-top:0}
.sv-projcard{border:1px solid #e3e9f2;border-radius:7px;padding:6px 9px;background:#fbfdff}
.sv-projname{font-size:13.5px;font-weight:600;color:#1f2937;word-break:break-all;line-height:1.4}
.sv-projfile{font-size:11px;color:#6b84c0;margin-top:3px;word-break:break-all}
.sv-stat{display:flex;align-items:center;justify-content:space-between;border:1px solid #e3e9f2;border-radius:7px;padding:3px 9px;background:#fff;min-height:28px}
.sv-stat span{color:#64748b;font-size:12.5px}
.sv-stat b{color:#005fae;font-size:14px;font-variant-numeric:tabular-nums}
.sv-nav {width:100%;text-align:left;display:flex;align-items:center;gap:7px;border:none;background:transparent;color:#1f2937;border-radius:7px;padding:5px 9px;font-size:13px;min-height:30px}
.sv-nav:hover{background:#e4edfb;color:#005fae}
.sv-nav[aria-pressed=true]{background:#e4edfb;color:#005fae;font-weight:600}
.sv-nav[disabled]{color:#b6c2d2;cursor:default;background:transparent}
.sv-sidefoot{margin-top:auto;color:#94a3b8;font-size:11px;padding-top:2px;line-height:1.3;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.sv-content{flex:1;min-width:0;min-height:0;padding:12px;display:flex;flex-direction:column;overflow:hidden}
.sv-empty{flex:1;display:flex;align-items:center;justify-content:center;color:#94a3b8;font-size:15px;background:#fff;border:1px solid #e3e9f2;border-radius:10px}
.sv-card{flex:1;min-height:0;background:#fff;border:1px solid #e3e9f2;border-radius:10px;padding:14px 18px 16px;display:flex;flex-direction:column;overflow:hidden;box-shadow:0 1px 3px #1738590c}
.sv-card[hidden]{display:none!important}
.sv-cardhead{display:flex;align-items:flex-start;gap:10px;margin-bottom:10px;flex:none}
.sv-cardtitle{font-size:16px;font-weight:700;color:#163453;margin:0}
.sv-formhint{font-size:12px;color:#7b8ca0;margin-top:3px}
.sv-btn{border:none;background:#005fae;color:#fff;border-radius:7px;padding:7px 16px;font-weight:500;min-height:33px;white-space:nowrap}
.sv-btn:hover{background:#16368f}
.sv-btn:disabled{background:#c7d7f5;color:#f0f4ff;cursor:default}
.sv-btn.ghost{background:#fff;color:#005fae;border:1px solid #dbe5f6}
.sv-btn.ghost:hover{background:#e4edfb}
.sv-btn.danger{background:#ef4444;color:#fff}
.sv-btn.danger:hover{background:#dc2626}
.sv-btn.small{min-height:29px;padding:4px 12px;font-size:12.5px}
.sv-projectgrid{flex:1;min-height:0;display:flex;gap:18px;overflow:hidden}
.sv-subcard{background:#fff;border:1px solid #e8edf5;border-radius:8px;padding:14px;overflow:auto;min-height:0}
.sv-projectgrid .sv-subcard:first-child{flex:1;min-width:0}
.sv-route{border-color:#e3e9f2;display:flex;flex-direction:column;align-items:center;gap:12px;width:420px;flex:none}
.sv-fieldlabel{font-size:13px;color:#475569;font-weight:500;display:block;margin-bottom:6px}
.sv-fieldrow{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:9px}
.sv-field{min-width:0}
.sv-wrap input[type=text],.sv-wrap textarea,.sv-wrap select{width:100%;box-sizing:border-box;border:1px solid #d7e0ec;border-radius:6px;background:#fff;color:#1f2937;font:13px/1.55 "Microsoft YaHei UI","Microsoft YaHei",sans-serif;padding:7px 9px;outline:none}
.sv-wrap input[type=text]{height:36px}
.sv-wrap textarea{resize:vertical;min-height:58px}
.sv-wrap input[type=text]:focus,.sv-wrap textarea:focus{border-color:#005fae;box-shadow:0 0 0 2px #005fae1a}
.sv-routebox{width:360px;height:230px;max-width:100%;border:1px dashed #cbd5e1;border-radius:8px;background:#f8fafc;display:flex;align-items:center;justify-content:center;color:#94a3b8;overflow:hidden}
.sv-routebox img{max-width:100%;max-height:100%;object-fit:contain;display:block}
.sv-routename{color:#005fae;font-size:12px;text-align:center;word-break:break-all}
.sv-obstaclehead{display:flex;align-items:center;gap:8px;flex:none;margin-bottom:12px}
.sv-obstaclehead .sv-cardtitle{margin-right:auto}
.sv-tablewrap{flex:1;min-height:0;overflow:auto;border:1px solid #e3e9f2;border-radius:6px;background:#fff}
.sv-table{width:100%;border-collapse:collapse;font-size:12.5px}
.sv-table th{position:sticky;top:0;z-index:1;background:#f1f5fb;color:#475569;font-weight:600;padding:9px 8px;border-bottom:1px solid #dbe4ef;white-space:nowrap;text-align:left}
.sv-table td{padding:8px;border-bottom:1px solid #eef2f7;color:#1f2937;white-space:nowrap;max-width:240px;overflow:hidden;text-overflow:ellipsis}
.sv-table tbody tr:nth-child(even){background:#f7faff}
.sv-table tbody tr{cursor:pointer}
.sv-table tbody tr:hover{background:#eef5ff}
.sv-table tbody tr.sel{background:#dbeafe}
.sv-table .sv-emptytd{text-align:center;color:#94a3b8;padding:28px 8px;cursor:default}
.sv-statusbar{flex:none;height:26px;background:#fff;border-top:1px solid #e3e9f2;display:flex;align-items:center;padding:0 14px;color:#64748b;font-size:12px;gap:12px}
.sv-statusbar b{font-weight:500;color:#334155}
.sv-modal{position:absolute;inset:0;z-index:50;background:#0f172a59;display:flex;align-items:center;justify-content:center;padding:22px}
.sv-dialog{background:#fff;border-radius:10px;box-shadow:0 20px 60px #0f2a5c55;display:flex;flex-direction:column;max-height:92%;max-width:94%;overflow:hidden;color:#1f2937}
.sv-dialoghead{flex:none;display:flex;align-items:center;padding:13px 18px;border-bottom:1px solid #e3e9f2}
.sv-dialoghead h3{margin:0;font-size:15px;color:#163453}
.sv-dialog-x{margin-left:auto;border:none;background:transparent;color:#64748b;font-size:16px;width:28px;height:28px;border-radius:5px}
.sv-dialog-x:hover{background:#eef2f7;color:#ef4444}
.sv-dialogbody{flex:1;min-height:0;overflow:auto;padding:16px 20px}
.sv-dialogfoot{flex:none;display:flex;justify-content:flex-end;gap:10px;padding:10px 18px 14px;border-top:1px solid #eef2f7;background:#fbfdff}
.sv-msg{padding:16px 20px;white-space:pre-wrap;line-height:1.8;color:#334155;overflow:auto;max-height:60vh}
.sv-picktable{width:100%;border-collapse:collapse}
.sv-picktable th{text-align:left;color:#64748b;font-size:12px;padding:6px 8px;border-bottom:1px solid #e3e9f2}
.sv-picktable td{padding:8px;border-bottom:1px solid #f1f5f9;font-size:13px}
.sv-picktable tbody tr{cursor:pointer}
.sv-picktable tbody tr:hover{background:#eef5ff}
.sv-pickname{font-weight:600;color:#1f2937}
.sv-pickmeta{color:#64748b;font-size:12px}
.sv-ob-editor{display:flex;flex-direction:column;gap:10px}
.sv-ob-row{display:flex;gap:10px;align-items:flex-start}
.sv-ob-cell{flex:1;min-width:0;display:flex;gap:8px;align-items:center}
.sv-ob-cell>.sv-fieldlabel{flex:0 0 120px;margin:0;white-space:nowrap;text-align:right}
.sv-ob-cell input,.sv-ob-cell textarea{flex:1}
.sv-ob-full{display:flex;flex-direction:column;gap:6px}
.sv-ob-fullhead{display:flex;align-items:center;gap:8px}
.sv-ob-fullhead .sv-fieldlabel{margin:0}
.sv-ob-hint{font-size:12px;color:#94a3b8}
.sv-ob-photos{flex-direction:column;align-items:stretch}
.sv-photorow{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.sv-photobadge{font-size:12px;background:#eef2f8;color:#64748b;border-radius:10px;padding:2px 9px}
.sv-thumbs{display:flex;gap:8px;flex-wrap:wrap;margin-top:4px}
.sv-thumb{position:relative;width:96px;height:76px;border:1px solid #e3e9f2;border-radius:4px;background:#f8fafc;display:flex;align-items:center;justify-content:center;overflow:hidden}
.sv-thumb img{max-width:90px;max-height:66px;object-fit:contain;display:block}
.sv-thumb button{position:absolute;top:1px;right:1px;width:18px;height:18px;border:none;border-radius:3px;background:#ffffffd9;color:#ef4444;font-size:11px;line-height:1;padding:0;display:flex;align-items:center;justify-content:center}
.sv-thumb button:hover{background:#fee2e2}
.sv-previewframe{width:min(960px,88vw);height:min(72vh,720px);border:1px solid #e3e9f2;border-radius:8px;background:#fff}
.sv-previewtip{color:#1f2937;font-size:13px;margin-bottom:10px}
.sv-previewload{display:flex;align-items:center;justify-content:center;color:#6b7280;font-size:14px;background:#fff;border:1px solid #e3e9f2;border-radius:8px;width:min(960px,88vw);height:min(72vh,720px)}
.sv-toast{position:absolute;right:18px;bottom:40px;z-index:45;background:#173a5e;color:#fff;font-size:13px;padding:8px 14px;border-radius:6px;box-shadow:0 4px 16px #081c3040;max-width:70%}
.sv-hidden{display:none!important}
.sv-inputrow{display:flex;gap:10px;align-items:center}
.sv-inputrow input{flex:1}
@media (max-width:1000px){.sv-side{width:196px}.sv-route{width:330px}.sv-routebox{width:300px;height:196px}.sv-ob-cell>.sv-fieldlabel{flex-basis:96px}}
`;

  const KIND_META = {
    bridge: {
      title: "桥梁", label: "桥梁",
      fields: [
        ["name", "桥梁名称", "entry"], ["km_value", "公路里程(K值)", "entry"], ["road_number", "道路编号", "entry"],
        ["span", "跨距(m)", "entry"], ["width", "桥面宽(m)", "entry"], ["rail_height", "护栏高(m)", "entry"],
        ["beam_thickness", "梁厚度(m)", "entry"], ["bridge_type", "桥梁类型", "combo", "bridge_types"],
        ["passage_measure", "通行措施", "combo", "passage_measures.bridge"], ["description", "汇总与补充", "gen"]
      ],
      groups: [["name", "bridge_type"], ["km_value", "road_number"], ["span", "width"], ["rail_height", "beam_thickness"], ["passage_measure"], ["description"]]
    },
    high: {
      title: "高空障碍", label: "高空障碍",
      fields: [
        ["name", "障碍名称", "entry"], ["km_value", "公路里程(K值)", "entry"], ["road_number", "道路编号", "entry"],
        ["min_height", "净空高度(m)", "entry"], ["passage_measure", "通行措施", "combo", "passage_measures.high"],
        ["description", "汇总与补充", "gen"]
      ],
      groups: [["name", "km_value"], ["road_number", "min_height"], ["passage_measure"], ["description"]]
    },
    road: {
      title: "道路障碍", label: "道路障碍",
      fields: [
        ["name", "道路名称", "entry"], ["km_value", "公路里程(K值)", "entry"], ["road_number", "道路编号", "entry"],
        ["road_standard", "公路标准", "combo", "road_standards"], ["road_data", "公路数据", "textarea"],
        ["passage_measure", "通行措施", "combo", "passage_measures.road"], ["description", "汇总与补充", "gen"]
      ],
      groups: [["name", "road_standard"], ["km_value", "road_number"], ["passage_measure"], ["road_data"], ["description"]]
    },
    other: {
      title: "其他障碍", label: "其他障碍",
      fields: [
        ["name", "障碍名称", "entry"], ["km_value", "公路里程(K值)", "entry"], ["road_number", "道路编号", "entry"],
        ["obstacle_data", "障碍数据", "entry"], ["passage_measure", "通行措施", "combo", "passage_measures.other"],
        ["description", "汇总与补充", "gen"]
      ],
      groups: [["name", "km_value"], ["road_number", "obstacle_data"], ["passage_measure"], ["description"]]
    }
  };
  const KIND_ORDER = ["bridge", "high", "road", "other"];

  const pad2 = n => String(n).padStart(2, "0");
  function fmtTime(v) {
    if (typeof v === "number") {
      const d = new Date(v * 1000);
      return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())} ${pad2(d.getHours())}:${pad2(d.getMinutes())}`;
    }
    return String(v || "").replace("T", " ").slice(0, 16);
  }
  const esc = s => String(s == null ? "" : s).replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;").replaceAll('"', "&quot;");

  function autoDescription(kind, val) {
    const seg = (label, v, unit = "") => { v = String(v || "").trim(); return v ? `${label}：${v}${unit}` : ""; };
    let parts;
    if (kind === "bridge") parts = [seg("桥梁名称", val.name), seg("桥梁类型", val.bridge_type), seg("跨距", val.span, "m"),
      seg("桥面宽", val.width, "m"), seg("护栏高", val.rail_height, "m"), seg("梁厚", val.beam_thickness, "m"), seg("改造方式", val.passage_measure)];
    else if (kind === "high") parts = [seg("障碍名称", val.name), seg("净空高度", val.min_height, "m"), seg("改造方式", val.passage_measure)];
    else if (kind === "road") parts = [seg("公路标准", val.road_standard), seg("公路数据", val.road_data), seg("通行措施", val.passage_measure)];
    else parts = [seg("障碍名称", val.name), seg("障碍数据", val.obstacle_data), seg("通行措施", val.passage_measure)];
    return parts.filter(Boolean).join("\n");
  }

  async function mount(root, api) {
    root.innerHTML = `<style>${STYLE}</style><div class="sv-wrap"><div class="extra-loading" style="margin:auto;text-align:center;color:#627991">正在加载道路勘测…</div></div>`;
    let opts;
    try {
      opts = await api.call("options", {});
      if (opts.error) throw Error(opts.error);
    } catch (e) {
      root.innerHTML = `<style>${STYLE}</style><div class="sv-wrap"><div class="extra-loading" style="margin:auto;text-align:center;color:#b52b2b">道路勘测模块加载失败：${esc(e.message || e)}</div></div>`;
      return;
    }

    const state = {
      current: null, snap: null, view: "project", selected: {}, projects: [], list: [],
      logo: !!opts.logo, watermark: !!opts.watermark, busy: false
    };

    const wrap = document.createElement("div");
    wrap.className = "sv-wrap";
    const meta = k => KIND_META[k];
    const fieldByKey = (kind, key) => meta(kind).fields.find(f => f[0] === key);
    const comboOptions = spec => spec === "bridge_types" ? opts.bridge_types : (spec === "road_standards" ? opts.road_standards : (opts.passage_measures||{})[spec.split(".")[1]] || []);

    wrap.innerHTML = `
      <div class="sv-topbar">
        <div class="sv-titlebox">
          <div class="sv-apptitle">${esc(opts.app_title)}</div>
          <div class="sv-appsub">${esc(opts.company)}</div>
        </div>
        <button class="sv-tool" data-act="new" title="创建一个新的 .db 项目文件">新建项目</button>
        <button class="sv-tool" data-act="open" title="打开已有的 .db 项目文件">打开项目</button>
        <button class="sv-tool" data-act="save" title="保存当前项目基础信息">保存项目</button>
        <button class="sv-tool" data-act="export" title="预览报告，可保存为 Word / PDF">导出文件</button>
        <span class="sv-spacer"></span>
        <div class="sv-moredrop">
          <button class="sv-tool sv-more" data-act="more">更多 ▾</button>
          <div class="sv-menu" hidden>
            <button data-more="importdb">导入数据库/带图备份(.db/.zip)</button>
            <div class="sv-menu-sep"></div>
            <button data-more="exportdb">导出兼容数据库(.db)</button>
            <button data-more="exportbundle">导出带图备份(.zip)</button>
            <div class="sv-menu-sep"></div>
            <button data-more="recent">打开最近项目</button>
            <button data-more="logo" class="sv-check ${state.logo ? "on" : ""}">报告LOGO（默认关闭）</button>
            <button data-more="watermark" class="sv-check ${state.watermark ? "on" : ""}">报告水印（默认关闭）</button>
            <div class="sv-menu-sep"></div>
            <button data-more="exportjson">导出JSON备份</button>
            <button data-more="importjson">导入JSON备份</button>
            <div class="sv-menu-sep"></div>
            <button data-more="clear">清空当前项目数据</button>
            <div class="sv-menu-sep"></div>
            <button data-more="about">关于</button>
          </div>
        </div>
      </div>
      <div class="sv-body">
        <aside class="sv-side">
          <div class="sv-sectlbl">当前项目</div>
          <div class="sv-projcard"><div class="sv-projname">未加载项目</div><div class="sv-projfile"></div></div>
          <div class="sv-sectlbl">数据统计</div>
          ${KIND_ORDER.map(k => `<div class="sv-stat"><span>${k === "high" ? "高空障碍" : k === "road" ? "道路障碍" : k === "other" ? "其他障碍" : "桥梁数"}</span><b data-stat="${k}">0</b></div>`).join("")}
          <div class="sv-sectlbl">功能模块</div>
          <button class="sv-nav" data-view="project" disabled>项目基础信息</button>
          <button class="sv-nav" data-view="bridge" disabled>桥梁描述</button>
          <button class="sv-nav" data-view="high" disabled>高空障碍描述</button>
          <button class="sv-nav" data-view="road" disabled>道路障碍描述</button>
          <button class="sv-nav" data-view="other" disabled>其他障碍描述</button>
          <div class="sv-sidefoot">项目与照片保存在工作台本地目录</div>
        </aside>
        <main class="sv-content">
          <div class="sv-empty">请先「新建项目」或「打开项目」开始录入</div>
          <section class="sv-card sv-projectpage" hidden>
            <div class="sv-cardhead">
              <div><h2 class="sv-cardtitle">项目基础信息</h2><div class="sv-formhint">填写勘测项目整体信息，并上传运输路线图</div></div>
              <span class="sv-spacer"></span>
              <button class="sv-btn" data-act="saveproject">保存项目信息</button>
            </div>
            <div class="sv-projectgrid">
              <div class="sv-subcard">
                <div class="sv-fieldrow">
                  <div class="sv-field"><label class="sv-fieldlabel">项目名称</label><input type="text" data-pf="project_name" placeholder="请填写"></div>
                  <div class="sv-field"><label class="sv-fieldlabel">勘测人</label><input type="text" data-pf="surveyor" placeholder="请填写"></div>
                </div>
                <div class="sv-fieldrow">
                  <div class="sv-field"><label class="sv-fieldlabel">拟通行货物参数</label><textarea data-pf="cargo_params" rows="2"></textarea></div>
                  <div class="sv-field"><label class="sv-fieldlabel">拟配车辆或设备</label><textarea data-pf="vehicle_config" rows="2"></textarea></div>
                </div>
                <div class="sv-fieldrow">
                  <div class="sv-field"><label class="sv-fieldlabel">勘测起点</label><input type="text" data-pf="start_point" placeholder="请填写"></div>
                  <div class="sv-field"><label class="sv-fieldlabel">勘测终点</label><input type="text" data-pf="end_point" placeholder="请填写"></div>
                </div>
                <div class="sv-fieldrow">
                  <div class="sv-field"><label class="sv-fieldlabel">里程(km)</label><input type="text" data-pf="distance" placeholder="请填写"></div>
                  <div class="sv-field"><label class="sv-fieldlabel">勘测时间</label><input type="text" data-pf="survey_date" placeholder="请填写"></div>
                </div>
                <div class="sv-field" style="margin-bottom:12px"><label class="sv-fieldlabel">备注</label><textarea data-pf="remarks" rows="2"></textarea></div>
                <div class="sv-field"><label class="sv-fieldlabel">物流环境总结</label><textarea data-pf="logistics_summary" rows="4"></textarea></div>
              </div>
              <div class="sv-subcard sv-route">
                <label class="sv-fieldlabel" style="align-self:flex-start">运输路线图</label>
                <div class="sv-routebox"><img alt="运输路线图" hidden><span class="sv-routeempty">暂无预览图片</span></div>
                <div class="sv-routename">未上传</div>
                <button class="sv-btn ghost" data-act="uploadroute">上传路线图</button>
              </div>
            </div>
          </section>
          <section class="sv-card sv-obspage" hidden>
            <div class="sv-obstaclehead">
              <h2 class="sv-cardtitle"></h2>
              <button class="sv-btn" data-act="obsnew">新建</button>
              <button class="sv-btn ghost" data-act="obsedit">编辑</button>
              <button class="sv-btn danger" data-act="obsdel">删除</button>
            </div>
            <div class="sv-tablewrap"><table class="sv-table"><thead></thead><tbody></tbody></table></div>
          </section>
        </main>
      </div>
      <div class="sv-statusbar"><b>就绪</b><span class="sv-statususer"></span><span class="sv-spacer"></span><span class="sv-statusfile"></span></div>
      <input type="file" accept=".json" data-file="json" hidden>
      <input type="file" accept=".db,.zip" data-file="db" hidden>
      <input type="file" accept="image/*" data-file="route" hidden>
      <input type="file" accept="image/*" multiple data-file="photos" hidden>
    `;
    root.replaceChildren(wrap);
    wrap.insertAdjacentHTML("afterbegin", `<style>${STYLE}</style>`);

    const $ = s => wrap.querySelector(s);
    const $$ = s => [...wrap.querySelectorAll(s)];
    const toastHost = () => wrap;

    async function svCall(action, payload) {
      const res = await api.call(action, payload || {});
      if (res && res.error) throw Error(res.error);
      return res;
    }
    function toast(text, ms = 2800) {
      wrap.querySelector(".sv-toast")?.remove();
      const el = document.createElement("div"); el.className = "sv-toast"; el.textContent = text; toastHost().append(el);
      setTimeout(() => el.remove(), ms);
    }
    api.toolbar($(".sv-topbar"));
    let dirty=false;
    function status(text){
      $(".sv-statusbar b").textContent=text;
      api.status({name:state.snap?$(".sv-projname").textContent:"",file:[dirty?"未保存":"", $(".sv-statususer").textContent, state.current].filter(Boolean).join(" · "),status:text});
    }
    wrap.addEventListener("input",e=>{
      if(e.target.matches("[data-pf]")&&state.snap){dirty=true;status("项目信息已修改")}
    });

    function closeOverlay(el) { el?.remove(); }
    function dialog({ title, bodyHtml, width = 520, footer = [], onClose, className = "" }) {
      const back = document.createElement("div"); back.className = "sv-modal";
      const dlg = document.createElement("div"); dlg.className = "sv-dialog " + className;
      dlg.style.width = typeof width === "number" ? width + "px" : width;
      dlg.innerHTML = `<div class="sv-dialoghead"><h3>${esc(title)}</h3><button class="sv-dialog-x" title="关闭">✕</button></div><div class="sv-dialogbody"></div><div class="sv-dialogfoot"></div>`;
      dlg.querySelector(".sv-dialogbody").innerHTML = bodyHtml || "";
      const close = () => { closeOverlay(back); onClose?.(); };
      dlg.querySelector(".sv-dialog-x").onclick = close;
      const foot = dlg.querySelector(".sv-dialogfoot");
      for (const b of footer) {
        const btn = document.createElement("button"); btn.className = "sv-btn" + (b.kind ? " " + b.kind : ""); btn.textContent = b.label;
        btn.onclick = () => b.onClick?.({ close, dlg, back });
        foot.append(btn);
      }
      dlg.querySelector(".sv-dialogbody").addEventListener("click", e => e.stopPropagation());
      back.append(dlg); wrap.append(back);
      return { back, dlg, close };
    }
    const alertBox = (title, body) => dialog({ title, bodyHtml: `<div class="sv-msg" style="padding:0">${esc(body || "")}</div>`, footer: [{ label: "知道了", onClick: ({ close }) => close() }] });
    const confirmBox = (title, body, onOk, okText = "确定") => dialog({ title, bodyHtml: `<div class="sv-msg" style="padding:0">${esc(body || "")}</div>`, footer: [{ label: "取消", onClick: ({ close }) => close() }, { label: okText, onClick: ({ close }) => { close(); onOk?.(); } }] });
    function promptBox(title, label, value, onOk, okText = "确定") {
      const d = dialog({
        title, bodyHtml: `<label class="sv-fieldlabel">${esc(label)}</label><div class="sv-inputrow"><input type="text" id="svPrompt" value="${esc(value || "")}" maxlength="80"></div>`,
        footer: [{ label: "取消", onClick: ({ close }) => close() }, { label: okText, onClick: ({ close, dlg }) => { const v = dlg.querySelector("#svPrompt").value.trim(); close(); if (v) onOk?.(v); } }]
      });
      const inp = d.dlg.querySelector("#svPrompt"); inp.focus(); inp.select();
      inp.addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); d.dlg.querySelector(".sv-dialogfoot .sv-btn:last-child").click(); } });
    }

    // ---- sidebar / render ----
    function applySnapshot(snap) {
      dirty=false;
      state.snap = snap; state.current = snap.file;
      if (state.view === "project") state.view = "project";
    }
    function setView(view) {
      if (!state.snap) { state.view = view; render(); return; }
      state.view = view; render();
    }
    function renderStats() {
      const stats = state.snap?.stats || { bridge: 0, high: 0, road: 0, other: 0 };
      for (const k of KIND_ORDER) { const el = wrap.querySelector(`[data-stat="${k}"]`); if (el) el.textContent = stats[k] || 0; }
    }
    function renderProjectFields() {
      const p = state.snap?.project || {};
      for (const inp of $$("[data-pf]")) inp.value = p[inp.dataset.pf] ?? "";
      const img = $(".sv-routebox img"), empty = $(".sv-routeempty"), name = $(".sv-routename");
      const url = p.route_map_url;
      if (url) { img.src = url; img.hidden = false; empty.hidden = true; name.textContent = (p.route_map_path || "").split("/").pop() || "已上传"; }
      else { img.hidden = true; img.removeAttribute("src"); empty.hidden = false; name.textContent = "未上传"; }
    }
    function renderObsTable() {
      const kind = state.view;
      if (!KIND_META[kind]) return;
      const cols = KIND_META[kind].fields.filter(f => f[0] !== "description").map(f => [f[1], f[0]]);
      $(".sv-obspage .sv-cardtitle").textContent = `已添加的${KIND_META[kind].title}`;
      $(".sv-table thead").innerHTML = `<tr>${cols.map(c => `<th>${esc(c[0])}</th>`).join("")}</tr>`;
      const rows = state.snap?.obstacles?.[kind] || [];
      const selId = state.selected[kind];
      $(".sv-table tbody").innerHTML = rows.length ? rows.map(r => `<tr data-id="${r.id}" class="${Number(r.id) === Number(selId) ? "sel" : ""}">${cols.map(c => `<td title="${esc(r[c[1]] ?? "")}">${esc(r[c[1]] ?? "")}</td>`).join("")}</tr>`).join("")
        : `<tr><td class="sv-emptytd" colspan="${cols.length}">暂无${KIND_META[kind].title}记录，点击右上角「新建」添加</td></tr>`;
      if (rows.length && !rows.some(r => Number(r.id) === Number(selId))) state.selected[kind] = -1;
      $$(".sv-table tbody tr[data-id]").forEach(tr => {
        tr.onclick = () => { state.selected[kind] = Number(tr.dataset.id); $$(".sv-table tbody tr").forEach(x => x.classList.toggle("sel", x === tr)); };
        tr.ondblclick = () => openObstacleDialog(kind, Number(tr.dataset.id));
      });
    }
    function render() {
      const has = !!state.snap;
      $(".sv-empty").hidden = has;
      $(".sv-projectpage").hidden = !has || state.view !== "project";
      $(".sv-obspage").hidden = !has || !KIND_META[state.view];
      $(".sv-projname").textContent = has ? ((state.snap.project?.project_name || "（未命名）")) : "未加载项目";
      $(".sv-projfile").textContent = has ? state.current : "";
      $(".sv-statusfile").textContent = has ? state.current : "未打开项目";
      $(".sv-statususer").textContent = has ? ((state.snap.project?.surveyor && `勘测人：${state.snap.project.surveyor}`) || "") : "";
      $$(".sv-nav").forEach(b => {
        b.disabled = !has;
        b.setAttribute("aria-pressed", String(has && b.dataset.view === state.view));
      });
      wrap.querySelector('[data-act="save"]').disabled = !has;
      wrap.querySelector('[data-act="export"]').disabled = !has;
      wrap.querySelector('[data-act="saveproject"]').disabled = !has;
      renderStats();
      status(has?"就绪":"请选择或新建项目");
      if (!has) return;
      if (state.view === "project") renderProjectFields();
      else if (KIND_META[state.view]) renderObsTable();
    }
    function applyList(list) { state.list = list.projects || []; }
    async function refreshList() {
      try { const list = await svCall("list"); applyList(list); return state.list; }
      catch (e) { return state.list; }
    }

    // ---- project operations ----
    function collectProjectForm() {
      const out = {};
      for (const inp of $$("[data-pf]")) out[inp.dataset.pf] = inp.value;
      return out;
    }
    async function saveProject(silent = false) {
      if (!state.snap) return alertBox("提示", "请先新建或打开一个项目");
      try {
        const res = await svCall("save_project", { file: state.current, project: collectProjectForm() });
        applySnapshot(res); render(); status("项目已保存");
        if (!silent) toast("项目基础信息已保存");
      } catch (e) { alertBox("错误", e.message || String(e)); }
    }
    function newProject() {
      promptBox("新建项目", "请输入项目名称（将创建为 .db 项目文件）", "新项目", async name => {
        try {
          let res;
          try { res = await svCall("create", { name }); }
          catch (e) {
            if (!/已存在/.test(e.message || "")) throw e;
            const ok = await new Promise(resolve => dialog({
              title: "同名项目已存在", bodyHtml: `<div class="sv-msg" style="padding:0">已存在项目「${esc(name)}」，是否覆盖？</div>`,
              footer: [
                { label: "取消", onClick: ({ close }) => { close(); resolve(false); } },
                { label: "覆盖", onClick: ({ close }) => { close(); resolve(true); } }
              ]
            }));
            if (!ok) return;
            res = await svCall("create", { name, overwrite: true });
          }
          applySnapshot(res); state.view = "project";
          await refreshList(); render(); status("项目创建成功");
          toast("项目创建成功！");
        } catch (e) { alertBox("新建失败", e.message || String(e)); }
      }, "创建");
    }
    async function openProject(file) {
      try {
        const res = await svCall("open", { file });
        applySnapshot(res); state.selected = {}; state.view = "project";
        render(); status("项目已打开"); toast("已打开项目：" + file);
      } catch (e) { alertBox("打开失败", e.message || String(e)); }
    }
    async function showProjectPicker() {
      const list = await refreshList();
      const rows = list.length ? list.map(p => `<tr data-file="${esc(p.file)}"><td><div class="sv-pickname">${esc(p.project_name || p.file)}</div><div class="sv-pickmeta">${esc(p.file)}</div></td><td style="text-align:right;color:#64748b;font-size:12px">${esc(fmtTime(p.updated_at))}</td></tr>`).join("")
        : `<tr><td colspan="2" style="text-align:center;color:#94a3b8;padding:22px">暂无历史项目，请先「新建项目」</td></tr>`;
      const d = dialog({
        title: "打开项目", width: 620,
        bodyHtml: `<table class="sv-picktable"><thead><tr><th>项目</th><th style="text-align:right">最近更新</th></tr></thead><tbody>${rows}</tbody></table>`,
        footer: [{ label: "取消", onClick: ({ close }) => close() }]
      });
      d.dlg.querySelectorAll("tbody tr[data-file]").forEach(tr => tr.onclick = () => { d.close(); openProject(tr.dataset.file); });
    }

    async function compressImage(file, maxSide = 1600) {
      const url = URL.createObjectURL(file);
      try {
        const img = await new Promise((resolve, reject) => { const i = new Image(); i.onload = () => resolve(i); i.onerror = () => reject(Error("图片无法读取")); i.src = url; });
        let w = img.naturalWidth, h = img.naturalHeight;
        const scale = Math.min(1, maxSide / Math.max(w, h));
        w = Math.max(1, Math.round(w * scale)); h = Math.max(1, Math.round(h * scale));
        const c = document.createElement("canvas"); c.width = w; c.height = h;
        const ctx = c.getContext("2d"); ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, w, h); ctx.drawImage(img, 0, 0, w, h);
        return c.toDataURL("image/jpeg", 0.86);
      } finally { URL.revokeObjectURL(url); }
    }
    async function uploadRouteFile(file) {
      if (!state.snap) return alertBox("提示", "请先新建或打开一个项目");
      try {
        status("正在上传路线图…");
        const data = await compressImage(file);
        const res = await svCall("set_route", { file: state.current, filename: (file.name || "route").replace(/\.[^.]+$/, "") + ".jpg", data });
        applySnapshot(res); render(); status("路线图已上传"); toast("路线图已上传");
      } catch (e) { alertBox("上传失败", e.message || String(e)); status("就绪"); }
    }

    // ---- obstacle dialog ----
    function tableIds(kind) { return (state.snap?.obstacles?.[kind] || []).map(r => r.id); }
    function openObstacleDialog(kind, id) {
      if (!state.snap) return alertBox("提示", "请先新建或打开一个项目");
      const spec = KIND_META[kind];
      const rec = id != null ? (state.snap.obstacles?.[kind] || []).find(r => Number(r.id) === Number(id)) : null;
      if (id != null && !rec) return alertBox("提示", "记录不存在，请刷新后重试。");
      const dlgState = {
        kind, id: rec ? rec.id : null,
        photos: rec ? (rec.photos || []).map(p => ({ rel: p.rel, thumb: p.thumb })) : [],
        lastAuto: "", generating: false, values: {}
      };
      const fmap = new Map(spec.fields.map(f => [f[0], f]));
      const bodyHtml = `<div class="sv-ob-editor"></div>`;
      const d = dialog({
        title: `${rec ? "编辑" : "新建"}${spec.title}`, width: 760,
        bodyHtml,
        footer: [
          { label: "取消", kind: "ghost", onClick: ({ close }) => close() },
          { label: `保存${spec.title}`, onClick: async ({ close }) => {
              const vals = collectObValues(d.dlg);
              if (!String(vals.name || "").trim()) return alertBox("提示", "请填写名称");
              vals.photo_paths = dlgState.photos.map(p => p.rel);
              try {
                const res = await svCall("obstacle_save", { file: state.current, kind, id: dlgState.id, data: vals });
                applySnapshot(res); render(); close(); status(`已保存${spec.title}记录`); toast(`已保存${spec.title}`);
              } catch (e) { alertBox("保存失败", e.message || String(e)); }
            } }
        ]
      });
      const editor = d.dlg.querySelector(".sv-ob-editor");
      const currentValues = () => collectObValues(d.dlg);
      function collectObValues(host) {
        const out = {};
        for (const f of spec.fields) {
          const el = host.querySelector(`[data-ob="${f[0]}"]`);
          out[f[0]] = el ? el.value : "";
        }
        return out;
      }
      function makeControl(f, val) {
        const [key, label, type] = f;
        if (type === "combo") {
          const listId = `svdl_${key}`;
          const options = comboOptions(f[3]);
          return `<input type="text" data-ob="${key}" list="${listId}" value="${esc(val)}" autocomplete="off">
            <datalist id="${listId}">${options.map(o => `<option value="${esc(o)}"></option>`).join("")}</datalist>`;
        }
        if (type === "textarea" || type === "gen") return `<textarea data-ob="${key}" rows="${type === "textarea" ? 3 : 5}">${esc(val)}</textarea>`;
        return `<input type="text" data-ob="${key}" value="${esc(val)}" autocomplete="off">`;
      }
      // Groups mirror the original dialog pairing rules.
      for (const group of spec.groups) {
        if (group.length === 1 && group[0] === "description") {
          const val = rec ? (rec.description || "") : "";
          editor.insertAdjacentHTML("beforeend", `<div class="sv-ob-full">
            <div class="sv-ob-fullhead"><span class="sv-fieldlabel">${esc(fmap.get("description")[1])}</span>
              <button type="button" class="sv-btn ghost small" data-obgen>✨ 生成汇总</button><span class="sv-ob-hint" data-obhint></span></div>
            ${makeControl(fmap.get("description"), val)}</div>`);
        } else if (group.length === 1 && group[0] === "road_data") {
          const val = rec ? (rec.road_data || "") : "";
          editor.insertAdjacentHTML("beforeend", `<div class="sv-ob-cell"><span class="sv-fieldlabel">${esc(fmap.get("road_data")[1])}</span>${makeControl(fmap.get("road_data"), val)}</div>`);
        } else {
          const cells = group.map(key => {
            const f = fmap.get(key); const val = rec ? (rec[key] ?? "") : "";
            return `<div class="sv-ob-cell"><span class="sv-fieldlabel">${esc(f[1])}</span>${makeControl(f, val)}</div>`;
          }).join("");
          editor.insertAdjacentHTML("beforeend", `<div class="sv-ob-row">${cells}${group.length === 1 ? '<div class="sv-ob-cell"></div>' : ""}</div>`);
        }
      }
      editor.insertAdjacentHTML("beforeend", `<div class="sv-ob-row sv-ob-photos">
        <div class="sv-photorow"><span class="sv-fieldlabel" style="margin:0">现场照片</span>
          <button type="button" class="sv-btn ghost small" data-uploadphotos>上传照片(最多${opts.max_photos}张)</button>
          <span class="sv-photobadge" data-photobadge>未上传</span></div>
        <div class="sv-thumbs" data-thumbs></div>
      </div>`);

      function renderThumbs() {
        const host = d.dlg.querySelector("[data-thumbs]");
        host.innerHTML = dlgState.photos.map((p, i) => `<div class="sv-thumb"><img src="${p.thumb || ""}" alt="照片 ${i + 1}"><button type="button" data-rm="${i}" title="移除照片">✕</button></div>`).join("");
        d.dlg.querySelector("[data-photobadge]").textContent = dlgState.photos.length ? `已上传${dlgState.photos.length}张` : "未上传";
        host.querySelectorAll("[data-rm]").forEach(btn => btn.onclick = () => { dlgState.photos.splice(Number(btn.dataset.rm), 1); renderThumbs(); });
      }
      const descEl = () => d.dlg.querySelector('[data-ob="description"]');
      function applyAuto(force) {
        if (dlgState.generating) return;
        const auto = autoDescription(kind, currentValues());
        const desc = descEl();
        if (force) {
          dlgState.generating = true; desc.value = auto; dlgState.lastAuto = auto; dlgState.generating = false;
          const hint = d.dlg.querySelector("[data-obhint]");
          hint.textContent = auto ? "已生成，可修改后保存" : "请先填写相应字段";
          setTimeout(() => { if (hint) hint.textContent = ""; }, 2400);
        } else if (!desc.value.trim() || desc.value === dlgState.lastAuto) {
          dlgState.generating = true; desc.value = auto; dlgState.lastAuto = auto; dlgState.generating = false;
        }
      }
      for (const f of spec.fields) {
        if (f[0] === "description") continue;
        d.dlg.querySelectorAll(`[data-ob="${f[0]}"]`).forEach(el => el.addEventListener("input", () => applyAuto(false)));
        d.dlg.querySelectorAll(`[data-ob="${f[0]}"]`).forEach(el => el.addEventListener("change", () => applyAuto(false)));
      }
      d.dlg.querySelector("[data-obgen]").onclick = () => applyAuto(true);
      d.dlg.querySelector("[data-uploadphotos]").onclick = () => {
        if (dlgState.photos.length >= opts.max_photos) return alertBox("提示", `最多上传${opts.max_photos}张照片`);
        photoFileInput.dataset.kind = kind; photoFileInput.click();
      };
      photoInputHandler = async files => {
        const remain = opts.max_photos - dlgState.photos.length;
        for (const file of [...files].slice(0, remain)) {
          try {
            const data = await compressImage(file);
            const res = await svCall("upload_photo", { file: state.current, filename: (file.name || "photo").replace(/\.[^.]+$/, "") + ".jpg", data });
            dlgState.photos.push({ rel: res.rel, thumb: res.thumb });
            renderThumbs();
          } catch (e) { alertBox("上传失败", e.message || String(e)); }
        }
        photoFileInput.value = "";
      };
      renderThumbs();
      if (rec && !String(rec.description || "").trim()) applyAuto(true); else dlgState.lastAuto = autoDescription(kind, rec || {});
    }

    // ---- report preview ----
    async function showReportPreview() {
      if (!state.snap) return alertBox("提示", "请先新建或打开一个项目");
      const d = dialog({
        title: "报告预览", width: "min(1000px,94vw)",
        bodyHtml: `<div class="sv-previewtip">以下为报告预览效果（与导出的 Word 排版一致），确认后点击下方“保存Word / 保存PDF”。</div><div class="sv-previewload">正在加载预览…</div>`,
        footer: [
          { label: "保存Word", onClick: async ({ close }) => { try { const r = await svCall("export_word", { file: state.current }); api.save(r.name, r.content); toast("Word 报告已生成，请选择保存位置。"); } catch (e) { alertBox("导出失败", e.message || String(e)); } } },
          { label: "保存PDF", onClick: async ({ close }) => { try { status("正在生成 PDF…"); const r = await svCall("export_pdf", { file: state.current }); api.save(r.name, r.content); status("就绪"); toast("PDF 报告已生成，请选择保存位置。"); } catch (e) { status("就绪"); alertBox("导出失败", e.message || String(e)); } } },
          { label: "取消", kind: "ghost", onClick: ({ close }) => close() }
        ]
      });
      try {
        const res = await svCall("report_preview", { file: state.current });
        const compact = res.html.replace("</style>", "html{overflow-x:hidden;}img{max-width:100%;height:auto;}td,th{padding:2px 3px;font-size:10px;}h1{font-size:13px;margin:10px 0 4px;}h2{font-size:12px;}p.txt{font-size:11px;}table{width:100%;table-layout:fixed;word-break:break-all;}th{white-space:normal;}.tbl-wrap{overflow:visible;margin:4px 0 8px;}</style>");
        const holder = d.dlg.querySelector(".sv-previewload");
        holder.outerHTML = "";
        const iframe = document.createElement("iframe");
        iframe.className = "sv-previewframe"; iframe.setAttribute("title", "道路勘测报告预览");
        iframe.srcdoc = compact;
        d.dlg.querySelector(".sv-dialogbody").append(iframe);
      } catch (e) {
        const holder = d.dlg.querySelector(".sv-previewload");
        if (holder) holder.textContent = "预览加载失败：" + (e.message || e);
      }
    }

    function showStats() {
      if (!state.snap) return alertBox("项目统计", "当前未打开项目");
      const s = state.snap.stats || {};
      const rows = [["bridge", "桥梁数"], ["high", "高空障碍数"], ["road", "道路障碍数"], ["other", "其他障碍数"]]
        .map(([k, label]) => `<div class="sv-stat" style="margin-bottom:8px"><span>${label}</span><b>${s[k] || 0}</b></div>`).join("");
      dialog({ title: "数据统计", width: 320, bodyHtml: rows, footer: [{ label: "关闭", onClick: ({ close }) => close() }] });
    }
    function showAbout() {
      const text = `${opts.app_title} ${opts.app_version}　${opts.company}\n` +
        `——————————————\n快速上手（第一次使用必看）\n` +
        `① 新建项目：点击“新建项目”，填写项目名称后确认，即可开始本次道路勘测。\n` +
        `② 打开项目：点击“打开项目”（或顶部菜单 更多 → 打开最近项目）选择已有项目。\n` +
        `③ 填写“项目基础信息”：完善勘测人、起止点、里程、勘测时间、备注、物流环境总结，并可上传运输路线图（用于报告）。\n` +
        `④ 录入 / 修改障碍（左侧导航 桥梁 / 高空障碍 / 道路障碍 / 其他障碍）：\n` +
        `　 · 点“新建”或“编辑”（或双击某一行）打开填写弹窗；\n` +
        `　 · 填好结构化字段后可点“✨ 生成汇总”自动拼接，也可手动修改；\n` +
        `　 · 现场照片：弹窗内点“上传照片”选择多张，缩略图可逐个删除；\n` +
        `　 · 点“保存”后自动刷新下方的统计数量。\n` +
        `⑤ 导出报告：点“导出文件”，先预览（与排版一致），确认后即可生成 Word / PDF 报告。\n` +
        `⑥ 备份：菜单 更多 → 导出兼容数据库(.db) / 导出带图备份(.zip) 保存项目；换个电脑用 更多 → 导入数据库/带图备份(.db/.zip) 恢复。\n` +
        `⑦ 精简：菜单 更多 → 清空当前项目数据 可一键清空当前项目全部数据（请谨慎）。\n` +
        `——————————————\n四类障碍字段、照片、Word 报告与备份导入导出一律共用同一套数据逻辑。`;
      alertBox("关于", text);
    }

    // ---- file inputs ----
    let photoInputHandler = null;
    const photoFileInput = wrap.querySelector('[data-file="photos"]');
    photoFileInput.addEventListener("change", async () => {
      const files = [...photoFileInput.files]; photoFileInput.value = "";
      if (photoInputHandler) await photoInputHandler(files);
    });
    const routeInput = wrap.querySelector('[data-file="route"]');
    routeInput.addEventListener("change", async () => { const f = routeInput.files[0]; routeInput.value = ""; if (f) await uploadRouteFile(f); });
    const jsonInput = wrap.querySelector('[data-file="json"]');
    let jsonImportText = null, jsonImportDone = null;
    jsonInput.addEventListener("change", async () => { const f = jsonInput.files[0]; jsonInput.value = ""; if (!f) return; jsonImportText?.(await f.text()); jsonImportDone?.(); });
    const dbInput = wrap.querySelector('[data-file="db"]');
    let dbImportDone = null;
    dbInput.addEventListener("change", async () => { const f = dbInput.files[0]; dbInput.value = ""; if (!f) return; if (dbImportDone) await dbImportDone(f); });
    function pickJsonFile() { return new Promise(resolve => { jsonImportText = resolve; jsonInput.click(); }); }
    function pickDbFile() { return new Promise(resolve => { dbImportDone = resolve; dbInput.click(); }); }
    function readAsBase64(file) {
      return new Promise((resolve, reject) => { const fr = new FileReader(); fr.onload = () => resolve(String(fr.result)); fr.onerror = () => reject(Error("读取文件失败")); fr.readAsDataURL(file); });
    }

    async function doExport(action) {
      if (!state.snap) return alertBox("提示", "请先新建或打开一个项目");
      try {
        status("正在导出…");
        const r = await svCall(action, { file: state.current });
        if (action === "export_json") api.save(r.name || "道路勘测数据备份.json", r.text || "");
        else api.save(r.name || "导出文件", r.content);
        status("就绪"); toast("已生成导出文件，请选择保存位置。");
      } catch (e) { status("就绪"); alertBox("导出失败", e.message || String(e)); }
    }

    // ---- top bar / views / more menu ----
    $$(".sv-nav").forEach(b => b.onclick = () => setView(b.dataset.view));
    wrap.querySelector(".sv-topbar").addEventListener("click", e => {
      const btn = e.target.closest("button"); if (!btn) return;
      if (btn.dataset.act === "more") { $(".sv-menu").hidden = !$(".sv-menu").hidden; return; }
      $(".sv-menu").hidden = true;
      switch (btn.dataset.act) {
        case "new": newProject(); break;
        case "open": showProjectPicker(); break;
        case "save": saveProject(); break;
        case "export": showReportPreview(); break;
      }
    });
    $(".sv-menu").addEventListener("click", async e => {
      const btn = e.target.closest("button[data-more]"); if (!btn) return;
      const act = btn.dataset.more;
      $(".sv-menu").hidden = true;
      try {
        switch (act) {
          case "recent": showProjectPicker(); break;
          case "exportdb": doExport("export_db"); break;
          case "exportbundle": doExport("export_bundle"); break;
          case "exportjson": doExport("export_json"); break;
          case "importjson": {
            if (!state.snap) return alertBox("提示", "请先打开一个项目");
            const text = await pickJsonFile();
            if (text == null) return;
            const res = await svCall("import_json", { file: state.current, text });
            applySnapshot(res); state.view = "project"; render(); toast("JSON 备份导入成功"); break;
          }
          case "importdb": {
            if (!state.snap) return alertBox("提示", "请先打开一个项目");
            const f = await pickDbFile(); if (!f) return;
            const data = await readAsBase64(f);
            const res = await svCall("import_db", { file: state.current, filename: f.name, data });
            applySnapshot(res); state.view = "project"; render(); toast("数据导入成功"); break;
          }
          case "logo": {
            state.logo = !state.logo;
            const res = await svCall("config", { logo: state.logo });
            state.logo = !!res.logo; btn.classList.toggle("on", state.logo);
            status(state.logo ? "已开启报告页眉 LOGO（对 Word/PDF/预览生效）" : "已关闭报告页眉 LOGO"); break;
          }
          case "watermark": {
            state.watermark = !state.watermark;
            const res = await svCall("config", { watermark: state.watermark });
            state.watermark = !!res.watermark; btn.classList.toggle("on", state.watermark);
            status(state.watermark ? "已开启报告水印（对 Word/PDF/预览生效）" : "已关闭报告水印"); break;
          }
          case "clear": {
            if (!state.snap) return alertBox("提示", "请先新建或打开一个项目");
            confirmBox("清空数据", "确定清空当前项目的全部数据吗？此操作不可恢复。", async () => {
              try { const res = await svCall("clear", { file: state.current }); applySnapshot(res); state.selected = {}; render(); toast("数据已清空"); }
              catch (e2) { alertBox("清空失败", e2.message || String(e2)); }
            }, "清空");
            break;
          }
          case "about": showAbout(); break;
        }
      } catch (e) { alertBox("操作失败", e.message || String(e)); }
    });
    wrap.addEventListener("click", e => {
      if (!e.target.closest(".sv-moredrop")) $(".sv-menu").hidden = true;
    });
    wrap.querySelector('[data-act="saveproject"]').onclick = () => saveProject();
    wrap.querySelector('[data-act="uploadroute"]').onclick = () => routeInput.click();
    wrap.querySelector(".sv-obspage").addEventListener("click", e => {
      const btn = e.target.closest("button[data-act]"); if (!btn) return;
      const kind = state.view;
      if (!KIND_META[kind]) return;
      if (btn.dataset.act === "obsnew") openObstacleDialog(kind, null);
      else if (btn.dataset.act === "obsedit") {
        const id = state.selected[kind];
        if (id == null || id < 0) return alertBox("提示", "请先在表格中选择一条记录");
        openObstacleDialog(kind, id);
      } else if (btn.dataset.act === "obsdel") {
        const id = state.selected[kind];
        if (id == null || id < 0) return alertBox("提示", "请先在表格中选择一条记录");
        confirmBox("删除记录", `确定删除选中的${KIND_META[kind].title}记录吗？`, async () => {
          try { const res = await svCall("obstacle_delete", { file: state.current, kind, id }); applySnapshot(res); state.selected[kind] = -1; render(); toast("已删除记录"); }
          catch (e2) { alertBox("删除失败", e2.message || String(e2)); }
        }, "删除");
      }
    });

    // initial: no auto-open, matching original empty state until the user picks a project.
    await refreshList();
    render();
  }

  return { mount };
})();
