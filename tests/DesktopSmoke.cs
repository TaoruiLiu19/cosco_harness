using System;
using System.IO;
using System.Diagnostics;
using System.Threading.Tasks;
using System.Windows.Forms;
using System.Drawing;
using Microsoft.Web.WebView2.Core;

sealed partial class Workbench
{
    [System.Runtime.InteropServices.DllImport("user32.dll")]
    static extern IntPtr GetWindow(IntPtr parent,int cmd);
    static bool IsWindowChild(IntPtr parent){return GetWindow(parent,5)!=IntPtr.Zero;}
    void CheckFrame(string stage)
    {
        var visible=VisibleFrame();
        var work=Screen.FromHandle(Handle).WorkingArea;
        Console.WriteLine("{0} work {1} visible {2} outer {3} client {4} restore {5}",stage,work,visible,Bounds,RectangleToScreen(ClientRectangle),RestoreBounds);
        if(visible!=work || !work.Contains(RestoreBounds))throw new Exception("Window outside monitor working area.");
    }
    async Task Verify()
    {
        CheckFrame("startup");
        var core=view.CoreWebView2;
        if(!tray.Visible || tray.Icon==null || !Visible) throw new Exception("Tray missing.");
        if(WindowState!=FormWindowState.Maximized || menu.Items[0].Text!="AI工作" || menu.Items[1].Text!="验算工作台")
            throw new Exception("Startup state or tray order incorrect.");
        string check=await core.ExecuteScriptAsync(@"(()=>{
            const r=document.querySelector('#app').shadowRoot;
            if(!r.querySelector('#home').hidden || r.querySelector('nav button:first-child').textContent.trim()!=='AI工作' ||
               r.querySelectorAll('nav button').length!==2 || r.querySelector('#chat').getAttribute('aria-pressed')!=='true' ||
               r.querySelector('#results') || r.textContent.includes('成果中心') ||
               r.querySelector('#exit') || r.textContent.includes('收至托盘') ||
               r.querySelector('.brand').getBoundingClientRect().left>36 ||
               r.querySelector('#theme') || innerWidth-r.querySelector('#help').getBoundingClientRect().right>36 ||
               r.textContent.includes('返回对话') || r.querySelector('input[type=password]'))return false;
            return r.querySelectorAll('.task').length===5 && r.querySelector('.layout').hidden &&
                !r.querySelector('fieldset,#drawing > *') && !r.querySelector('.task[aria-pressed=true]')
        })()");
        if(check!="true")throw new Exception("Entry point did not render.");
        for(int i=0;i<2400 && !ready && chatFailure==null;i++)await Task.Delay(30);
        if(!ready || !chat.Visible || !Visible)throw new Exception("Chat button: "+chatFailure);
        var original=chat;
#if PORTABLE
        if(!server.MainModule.FileName.StartsWith(Desktop.Project,StringComparison.OrdinalIgnoreCase))throw new Exception("External DSH");
        foreach(var browser in new[]{view,chat}){
            using(var process=Process.GetProcessById((int)browser.CoreWebView2.BrowserProcessId)){
                if(!process.MainModule.FileName.StartsWith(Desktop.BrowserFolder+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))throw new Exception("External WebView2");
            }
        }
        Console.WriteLine("Bundled DSH and both fixed WebView2 processes verified.");
#endif
        bool composerReady=false;
        for(int i=0;i<1200;i++){
            if(i==170 || i==400 || i==1150)
                Console.WriteLine("AI startup state "+await chat.CoreWebView2.ExecuteScriptAsync("JSON.stringify([document.readyState,document.querySelectorAll('[contenteditable]').length,document.body.innerText.slice(0,180)])"));
            if(await chat.CoreWebView2.ExecuteScriptAsync("!!document.querySelector('[contenteditable=true]')?.getClientRects().length")=="true"){
                composerReady=true;
                break;
            }
            await Task.Delay(30);
        }
        if(!composerReady)throw new Exception("AI composer did not become visible.");
        Mark("AI composer");
        Console.WriteLine("Chat bounds {0}, client {1}, service HWND {2}",chat.Bounds,ClientSize,server.MainWindowHandle);
        if(chat.Top<50 || chat.Bottom!=ClientSize.Height || chat.Width!=ClientSize.Width || server.MainWindowHandle!=IntPtr.Zero)
            throw new Exception("Chat is not embedded below the shared header.");
        await Task.Delay(1600);
        using(var output=File.Create(Path.Combine(Desktop.Root,"chat.png")))
            await chat.CoreWebView2.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Png,output);
        if(await chat.CoreWebView2.ExecuteScriptAsync("document.body.innerText.includes('预览版说明') || document.body.innerText.includes('添加 API 密钥以开始') || !document.querySelector('[data-cosco-mark]')")=="true")throw new Exception("First-run UI or missing brand.");
        if(await chat.CoreWebView2.ExecuteScriptAsync("!!document.querySelector('input[type=password],#desktop-onboarding-title')")=="true")throw new Exception("Login or onboarding");
        if(await chat.CoreWebView2.ExecuteScriptAsync("(()=>{const input=document.querySelector('[contenteditable=true]'); if(!input)return false;input.focus();return document.execCommand('insertText',false,'切换测试草稿');})()")!="true")
            throw new Exception("Chat draft input failed.");
        await core.ExecuteScriptAsync("document.querySelector('#app').shadowRoot.querySelector('nav [data-page=home]').click()");
        await Task.Delay(300);
        if(chat.Visible)throw new Exception("Chat not hidden.");
        for(int i=0;i<100&&!reviewVerified;i++)await Task.Delay(75);
        if(!reviewVerified)throw new Exception("DSH review tools unavailable");
        var pendingCheck=await core.ExecuteScriptAsync(@"(()=>{
            const r=document.querySelector('#app').shadowRoot;
            if(r.querySelector('fieldset,#drawing > *') || !r.querySelector('.layout').hidden)return false;
            r.querySelector('.task').click();
            return [r.querySelector('#pending').hidden,r.querySelector('#stability-panel').hidden?'hidden':'']
        })()");
        if(pendingCheck!="[false,\"\"]") throw new Exception("Review state "+pendingCheck);
        await core.ExecuteScriptAsync("(()=>{let r=document.querySelector('#app').shadowRoot;r.querySelector('#pending').click();r.querySelector('#cancel').click()})()");
        string[] models={
            Directory.GetFiles(@"E:\稳定性系统\examples","例3-1*.stab_model")[0],
            Directory.GetFiles(@"E:\HAILPVS\repo","示例5_*.model")[0],
            @"E:\吊装\liftcalc\cases\crane\crane-002\case.json"
        };

        string stableFrame="document.getElementById('app').shadowRoot.querySelector('#stability-panel').contentWindow";
        for(int i=0;i<160;i++){
            if(await core.ExecuteScriptAsync("!!"+stableFrame+".stableEditor")=="true")break;
            await Task.Delay(100);
        }
        if(await core.ExecuteScriptAsync("!!"+stableFrame+".stableEditor")!="true")throw new Exception("Stability UI missing");
        string sample=QuoteJs(File.ReadAllText(models[0]));
        var accepted=await core.ExecuteScriptAsync("(()=>{let w="+stableFrame+";let obj=JSON.parse("+sample+");obj.case_name='托盘测试';w.stableEditor.apply(obj);w.stableEditor.calculate();return true})()");
        if(accepted!="true")throw new Exception("Stability import failed");
        for(int i=0;i<300;i++){
            if(await core.ExecuteScriptAsync("!"+stableFrame+".document.querySelector('#results-page').hidden")=="true")break;
            await Task.Delay(100);
        }
        if(await core.ExecuteScriptAsync("!"+stableFrame+".document.querySelector('#results-page').hidden")!="true")throw new Exception("Stability calculation failed");
        await core.ExecuteScriptAsync(stableFrame+".document.querySelector('#result-tab-drawings').click()");
        bool plotted=false;
        for(int i=0;i<350;i++){
            if(await core.ExecuteScriptAsync(stableFrame+".document.querySelector('#drawing-image').naturalWidth>0")=="true"){plotted=true;break;}
            await Task.Delay(100);
        }
        if(!plotted)throw new Exception("No stability plot");
        Console.WriteLine("Stability integrated panel, calculation and DXF preview passed.");
        await core.ExecuteScriptAsync("document.getElementById('app').shadowRoot.querySelectorAll('.task')[1].click()");
        for(int i=0;i<200&&!roadReady;i++)await Task.Delay(100);
        Console.WriteLine("Road info top="+roadTop+" ready="+roadReady+" worker="+(roadWorker==null?"none":roadWorker.HasExited?"exit":"running")+" visible="+(roadHost!=null&&roadHost.Visible)+" child="+(roadHost!=null&&IsWindowChild(roadHost.Handle)));
        if(!roadReady||!roadHost.Visible||ClientSize.Height-roadHost.Bottom<20||roadHost.Top<70||!IsWindowChild(roadHost.Handle))throw new Exception("Road not hosted");
        await core.ExecuteScriptAsync("(()=>{const h=document.getElementById('app'),fn=h.roadUpdate;h.roadUpdate=p=>{h.checkedBend=p.result?.state;fn(p)}})()");
        SendRoad("{\"model\":"+File.ReadAllText(models[1]).Replace("\r","").Replace("\n","")+",\"run\":true}");
        bool roadOK=false;
        for(int i=0;i<500;i++){
            await Task.Delay(100);
            if(await core.ExecuteScriptAsync("!!document.getElementById('app').checkedBend")=="true"){roadOK=true;break;}
        }
        if(!roadOK)throw new Exception("Road solver did not return a verdict");
        Console.WriteLine("Road native child, model input, solver, review bridge passed.");

        await core.ExecuteScriptAsync("document.querySelector('#app').shadowRoot.querySelectorAll('.task')[2].click()");
        bool hasGuide=false;
        for(int tries=0;tries<100;tries++){
            string visible=await core.ExecuteScriptAsync(@"(()=>{
                const root=document.querySelector('#app').shadowRoot.querySelector('#hoist').shadowRoot;
                root?.querySelector('[data-mode=single]')?.click();
                return !!root?.querySelector('.load3d-svg')?.getClientRects().length
            })()");
            if(visible=="true"){hasGuide=true;break;}
            await Task.Delay(100);
        }
        if(!hasGuide)throw new Exception("No lazy-loaded single crane diagram");
        Console.WriteLine("Hoist lazy load and input guide verified.");
        foreach(int module in new[]{2}){
            string content=QuoteJs(File.ReadAllText(models[module]));
            string beforeRun=await core.ExecuteScriptAsync(@"(()=>{
                const r=document.querySelector('#app').shadowRoot;
                r.querySelectorAll('.task')["+module+@"].click();
                if("+module+@"===2){
                    if(r.querySelector('#hoist').hidden || r.querySelector('fieldset'))return false;
                }
                if(r.querySelector('#drawing > *')||[...r.querySelectorAll('form input,form select')].some(e=>e.value&&!['in-kind','in-lift'].includes(e.id)))return false;
                const dt=new DataTransfer();
                dt.items.add(new File(["+content+@"],'external.json'));
                const picker=r.querySelector('#file');picker.files=dt.files;picker.dispatchEvent(new Event('change'));
                return true
            })()");
            if(beforeRun!="true")throw new Exception("Expected blank module "+module);
            for(int i=0;i<80;i++){
                if(await core.ExecuteScriptAsync("document.querySelector('#app').shadowRoot.querySelector('#popup').open")=="true")break;
                await Task.Delay(50);
            }
            if(await core.ExecuteScriptAsync(@"(()=>{
                const r=document.querySelector('#app').shadowRoot;
                if(!r.querySelector('#title').textContent.startsWith('打开'))return false;
                r.querySelector('#ok').click();
                if("+module+@"===0){
                    let job=r.querySelector('#job0');job.value='托盘测试';job.dispatchEvent(new Event('input'));
                }
                r.querySelector('#validate').click();
                return !r.querySelector('#drawing > *')&&r.querySelector('.zoom').hidden
            })()")!="true")throw new Exception("Unexpected import or premature drawing");
            string result="";
            for(int i=0;i<600;i++){
                await Task.Delay(100);
                result=await core.ExecuteScriptAsync("(()=>{const r=document.querySelector('#app').shadowRoot;return r.querySelector('#detail').disabled?'':r.querySelector('#reason').textContent.slice(0,140)})()");
                if(result.Length>2)break;
            }
            Console.WriteLine("Source module "+module+" "+result);
            if(!result.Contains(new[]{"稳定性系统","HAILPVS","liftcalc"}[module]))throw new Exception("Source engine failed");
            if(module!=2 && await core.ExecuteScriptAsync("!!document.querySelector('#app').shadowRoot.querySelector('#drawing img')?.getClientRects().length")!="true")throw new Exception("No native image");
            if(module==2 && await core.ExecuteScriptAsync("!!document.querySelector('#app').shadowRoot.querySelector('#evidence tr.chosen')")!="true")throw new Exception("No table lookup");
        }
        foreach(string key in new[]{"survey","lashing"}){
            string root="document.querySelector('#app').shadowRoot";
            int index=key=="survey"?0:1;
            await core.ExecuteScriptAsync(root+".querySelectorAll('.extra-task')["+index+"].click()");
            bool mounted=false;
            for(int i=0;i<200;i++){
                string ok=await core.ExecuteScriptAsync("(()=>{const r="+root+@", b=r.querySelector('#extra-"+key+@" .suite-tools');
                    return !!b && b.offsetHeight===41 && b.querySelectorAll('button.suite-action').length>=4 &&
                        !r.querySelector('#suiteStatus').hidden && r.querySelector('#statusModule').innerText===r.querySelector('.task[aria-pressed=true]').innerText;
                    })()");
                if(ok=="true"){mounted=true;break;}
                await Task.Delay(100);
            }
            if(!mounted||roadHost.Visible)throw new Exception("Toolbar missing or covered: "+key);
            Console.WriteLine(key+" native bridge and toolbar loaded.");
        }
        await core.ExecuteScriptAsync("document.querySelector('#app').shadowRoot.querySelector('.task').click()");
        await Task.Delay(200);
        if(roadHost.Visible)throw new Exception("Road not hidden");
        using(var output=File.Create(Path.Combine(Desktop.Root,"desktop.png")))
            await core.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Png,output);
        var switchTime=Stopwatch.StartNew();
        await core.ExecuteScriptAsync("document.querySelector('#app').shadowRoot.querySelector('#ask').click()");
        for(int i=0;i<100 && !chat.Visible;i++)await Task.Delay(10);
        if(!chat.Visible || chat!=original)throw new Exception("AI navigation reloaded the window.");
        Console.WriteLine("Warm switch: "+switchTime.ElapsedMilliseconds+" ms");
        WindowState=FormWindowState.Normal;
        await Task.Delay(350);
        if(!Screen.FromHandle(Handle).WorkingArea.Contains(VisibleFrame()))throw new Exception("Restored window off-screen.");
        WindowState=FormWindowState.Maximized;
        await Task.Delay(450);
        CheckFrame("remaximized");
        WindowState=FormWindowState.Minimized;
        await Task.Delay(300);
        menu.Items[0].PerformClick();
        await Task.Delay(400);
        CheckFrame("tray restore");
        if(chat!=original || !Visible || !chat.Visible || Application.OpenForms.Count!=1)throw new Exception("Tray chat: "+chatFailure);
        if(await chat.CoreWebView2.ExecuteScriptAsync("document.querySelector('[contenteditable=true]').innerText.includes('切换测试草稿')")!="true")
            throw new Exception("Chat draft lost.");
        await chat.CoreWebView2.ExecuteScriptAsync("document.querySelector('[contenteditable=true]').focus();document.execCommand('selectAll');document.execCommand('delete')");
        await core.ExecuteScriptAsync("document.querySelector('#app').shadowRoot.querySelector('#help').click()");
        await Task.Delay(250);
        if(chat.Visible)throw new Exception("Help blocked by chat.");
        await core.ExecuteScriptAsync("document.querySelector('#app').shadowRoot.querySelector('#dismiss').click()");
        await Task.Delay(250);
        if(!chat.Visible)throw new Exception("Chat not restored.");
        menu.Items[1].PerformClick();
        await Task.Delay(250);
        if(!Visible || chat.Visible)throw new Exception("Restore failed.");
        WindowState=FormWindowState.Minimized;
        using(var other=Process.Start(new ProcessStartInfo(Application.ExecutablePath){UseShellExecute=false,CreateNoWindow=true})){
            await Task.Delay(1600);
            if(!other.HasExited || other.ExitCode!=0 || !Visible)throw new Exception("Second launch failed.");
        }
        if(await core.ExecuteScriptAsync(""+stableFrame+".stableEditor.read().case_name===\u0027托盘测试\u0027")!="true")
            throw new Exception("Input lost.");
        Console.WriteLine("Desktop passed: single frame, embedded DSH, no onboarding, company branding, chat draft and form retention, help, tray, single instance.");
        menu.Items[3].PerformClick();
    }
}
