<script setup lang="ts">
import {ref,watch} from "vue"
import type {Snapshot} from "./types"
const props=defineProps<{snapshot:Snapshot}>()
const zoom=ref(1),src=ref(""),error=ref("")
let serial=0
watch(()=>props.snapshot.id,async id=>{
 const tag=++serial;src.value="";error.value=""
 try {
  const bytes=await window.coscoLiftApi.cad(id)
  if(tag===serial)src.value="data:image/png;base64,"+bytes
 }catch(e){error.value=String(e)}
},{immediate:true})
</script>
<template>
 <div class="cadview">
  <div class="tools"><b>本次 DXF 核图</b><button @click="zoom=Math.max(1,zoom-.5)">−</button>
  <button @click="zoom=1">全图</button><button @click="zoom=Math.min(6,zoom+.5)">＋</button>
  <span>{{Math.round(100*zoom)}}%</span></div>
  <div class="scroll"><img v-if="src" :src="src" :style="{width:zoom*100+'%',height:zoom*100+'%'}" alt="本次 DXF 图纸"/><p v-else>{{error||'正在读取本次图纸的 DXF 实体…'}}</p></div>
 </div>
</template>
<style scoped>.cadview{min-height:0;display:flex;flex-direction:column;flex:1}.tools{padding:8px}.scroll{flex:1;overflow:auto;text-align:center}img{display:block;object-fit:contain}</style>
