import {createApp} from 'vue'
import LiftPanel from './LiftPanel.vue'
import './panel.css'
export function mount(host: HTMLElement, api:any, css:string){
  const root=host.shadowRoot||host.attachShadow({mode:"open"})
  const style=document.createElement("style")
  style.textContent=css
  const frame=document.createElement("div")
  frame.id="liftApp";frame.dataset.theme="light"
  root.replaceChildren(style,frame)
  window.coscoLiftApi=api
  const instance=createApp(LiftPanel)
  instance.mount(frame)
  return ()=>{instance.unmount();root.replaceChildren()}
}