const assert=require('node:assert/strict');
const source=require('node:fs').readFileSync(require('node:path').join(__dirname,'../thor_studio/runtime_hooks.py'),'utf8');
const match=source.match(/hw_text=hw_text\.replace\(marker,("(?:[^"\\]|\\.)*")\+marker\)/);
assert.ok(match);const code=JSON.parse(match[1]);
function fixture(t) {
 const nodes={};for(const k of ['hwGpuBar','hwVramBar','hwRamBar','hwCpuBar','gpu','vram','cpu','ram','mini','dot']){const label={textContent:''};nodes[k]={style:{},dataset:{},textContent:'orig',title:'',parentElement:{querySelector:()=>label},label,classList:{toggle:(name,v)=>nodes[k].warn=v}};}
 const doc={getElementById:id=>nodes[id]};
 const setBar=(id,pct)=>{nodes[id].style.width=pct.toFixed(1)+'%';nodes[id].dataset.lvl=pct>=90?'hot':pct>=75?'warn':'ok';return pct};
 new Function('d','document','gpuEl','vramEl','cpuEl','ramEl','miniEl','dotEl','setBar',code)({thor_hardware:t},doc,nodes.gpu,nodes.vram,nodes.cpu,nodes.ram,nodes.mini,nodes.dot,setBar);
 return nodes;
}
let t={kind:'shared_dram_hugetlb_pool',gpu_pct:0,gpu_temp:41.3,cpu_pct:6.1,cpu_temp:42,tj_temp:43,pool_total_gb:45,pool_used_gb:0,pool_reserved_gb:0,ram_total_gb:13.7,ram_used_gb:8.1,ram_available_gb:5.6,shared_total_gb:58.7};
let n=fixture(t);
assert.equal(n.vram.label.textContent,'GPU Pool');assert.equal(n.vram.textContent,'0.0/45.0 GiB');assert.equal(n.ram.label.textContent,'Host RAM');assert.equal(n.ram.textContent,'8.1/13.7 GiB');assert.equal(n.gpu.textContent,'0% · 41.3°C');assert.equal(n.cpu.textContent,'6%');assert.equal(n.hwRamBar.dataset.lvl,'ok');
n=fixture({...t,gpu_pct:95,pool_used_gb:44});assert.equal(n.hwGpuBar.dataset.lvl,'hot');assert.equal(n.hwVramBar.dataset.lvl,'hot');assert.equal(n.dot.warn,true);
n=fixture({...t,gpu_pct:null,gpu_temp:null,cpu_pct:null,pool_used_gb:null,ram_used_gb:null});assert.equal(n.gpu.textContent,'--');assert.equal(n.vram.textContent,'--');assert.equal(n.cpu.textContent,'--');assert.equal(n.ram.textContent,'--');for(const id of ['hwGpuBar','hwVramBar','hwRamBar','hwCpuBar'])assert.equal(n[id].dataset.lvl,'unknown');
n=fixture({...t,kind:'other'});assert.equal(n.gpu.textContent,'orig');console.log('19 assertions: display, unknown state, warning thresholds and non-THOR passthrough');
