(()=>{
'use strict';
const get=id=>document.getElementById(id);
const css=document.createElement('style');
css.textContent='.thor-light-video{display:flex;align-items:center;justify-content:center;width:100%;height:100%;min-height:42px;color:var(--muted,#9ca3af);background:rgba(127,127,127,.12);font-size:24px;text-decoration:none}.td-thumb.thor-light-video{width:76px;height:48px}';
document.head.append(css);
function media(){
 for(const v of document.querySelectorAll('video')) {
   v.preload='none';
   if(v.closest('#galRow')||v.classList.contains('td-thumb')){
    const a=document.createElement(v.closest('#galRow')?'span':'a');a.className=v.classList.contains('td-thumb')?'td-thumb thor-light-video':'thor-light-video';a.textContent='??;
    if(a.tagName==='A'){a.href=v.src;a.target='_blank';a.rel='noopener'}v.replaceWith(a)
   }
 }
}
let queued=false;new MutationObserver(()=>{if(!queued){queued=true;requestAnimationFrame(()=>{queued=false;media()})}}).observe(document.body,{childList:true,subtree:true});
let busy=false,last='',lastGallery=0;
async function refresh(){
 if(busy||document.hidden)return;busy=true;
 try{
 if(typeof taskPollTimer!=='undefined'&&!taskPollTimer){const t=await fetch('/api/task',{cache:'no-store'}).then(r=>r.json());if(t.running&&typeof startTaskWatch==='function')startTaskWatch(true)}
 if(typeof renderGallery==='function'&&Date.now()-lastGallery>=10000){
 lastGallery=Date.now();const g=await fetch('/api/gallery',{cache:'no-store'}).then(r=>r.json());
 const k=JSON.stringify((g.items||[]).map(x=>[x.rel,x.name,x.kind,x.url,x.mtime]));
 if(k!==last){last=k;galleryItems=g.items||[];renderGallery()}
 }
 }catch(e){}finally{busy=false}
}
window.addEventListener('load',()=>{media();refresh();setInterval(refresh,2000)});
document.addEventListener('visibilitychange',refresh);
window.addEventListener('load',()=>{
 if(typeof activeRecipeId!=='undefined'&&!activeRecipeId&&typeof recipes!=='undefined'&&recipes.some(r=>r.id==='thor_step600_beta8_v058')){
 applyRecipe('thor_step600_beta8_v058',{preserveCanvas:true});
 for(const [id,v] of [['pvDitQuant','int8'],['pvAttnQuant','fp8'],['pvCudaGraph','on']])if(get(id))get(id).value=v;
 schedulePreview(true)
 }
});

if(typeof browseFolder==='function'){
 const old=browseFolder;
 browseFolder=async function(id){
   if(!appStatus?.env?.model_path_locked)return old(id);
   const inp=get(id);if(!inp)return;
   const d=document.createElement('dialog');d.style.cssText='width:min(600px,90vw);padding:20px;max-height:80vh';
   const info=document.createElement('p'),list=document.createElement('div'),choose=document.createElement('button'),cancel=document.createElement('button');
   list.style.cssText='max-height:45vh;overflow:auto;display:grid;gap:6px';
   choose.textContent='????????;cancel.textContent='???';cancel.onclick=()=>d.close();
   let current=null;choose.onclick=()=>{if(current?.selectable){inp.value=current.path;d.close()}};
   d.append(info,list,cancel,choose);document.body.append(d);d.addEventListener('close',()=>d.remove(),{once:true});
   async function load(path){
    try{current=await apiJson('/api/pick-folder',{method:'POST',body:JSON.stringify({browse:true,purpose:id==='cfgSpillDir'?'spill':'models',path})});
    info.textContent=current.path+' ? ??? '+(current.free_bytes/1024**3).toFixed(1)+' GiB';list.replaceChildren();choose.disabled=!current.selectable;
    const add=(label,p)=>{const b=document.createElement('button');b.textContent=label;b.onclick=()=>load(p);list.append(b)};
    if(current.parent)add('?????,current.parent);for(const x of current.folders)add(x.name,x.path);
    }catch(e){info.textContent=e.message;choose.disabled=true}
   }
   d.showModal();await load('');
 };
}
if(typeof renderModelManager==='function'){
 const old=renderModelManager;
 renderModelManager=function(...args){
  if(appStatus?.env?.doctor?.hardware_capabilities?.is_thor_blackwell&&typeof mgrPrec!=='undefined'){
   if(!window.thorMgrInitialized){mgrPrec='int8';window.thorMgrInitialized=true}
   if(mgrPrec==='nvfp4')mgrPrec='int8'
  }
  const result=old.apply(this,args);
  if(appStatus?.env?.doctor?.hardware_capabilities?.is_thor_blackwell){
   if(get('mgrHwDesc'))get('mgrHwDesc').textContent='Thor SM110a ? NVFP4 ??? / INT8 DiT ? FP8 ?????;
   if(get('mgrDirInput'))get('mgrDirInput').readOnly=true;
   if(get('quantFmtSel'))get('quantFmtSel').value='int4';
  }
  return result;
 };
}
})();

;(()=>{
'use strict';
function mountThorProjectIdentity(){
  const top=document.querySelector('header.topbar');
  if(!top||document.getElementById('thorProjectIdentity'))return;
  const panel=document.createElement('aside');
  panel.id='thorProjectIdentity';
  panel.setAttribute('aria-label','Thor-H3 project identity');
  panel.setAttribute('data-i18n-skip','');
  panel.style.cssText='display:flex;align-items:center;flex-wrap:wrap;gap:4px 12px;padding:8px 12px;background:var(--surface);color:var(--ink);border-bottom:1px solid var(--line);font-size:12px;line-height:1.4;box-sizing:border-box;';
  const brand=document.createElement('strong');brand.textContent='Thor-H3 · NVIDIA Thor 专版';brand.style.fontSize='15px';
  const maintainer=document.createElement('span');maintainer.textContent='tobecsw · 专版适配与优化';
  const project=document.createElement('a');project.href='https://github.com/tobecsw/Thor-H3';project.textContent='GitHub';project.target='_blank';project.rel='noopener noreferrer';project.style.color='var(--blue)';
  const attribution=document.createElement('span');attribution.textContent='基于 Tela 与 Tela Studio 的独立适配 · 保留上游署名、免费声明及许可';attribution.style.color='var(--ink-3)';
  panel.append(brand,maintainer,project,attribution);
  top.before(panel);
  if(!document.title.startsWith('Thor-H3 · '))document.title='Thor-H3 · '+document.title;
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',mountThorProjectIdentity,{once:true});else mountThorProjectIdentity();
})();
