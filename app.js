"use strict";
const $=id=>document.getElementById(id);
let snapshot=null,page=0,busy=false;
const size=6;
const fmt=v=>v==null?"—":v;
const metric=(label,value,detail,cls="")=>'<div class="metric"><label>'+label+'</label><strong class="'+cls+'">'+value+'</strong><small>'+detail+'</small></div>';
function render(){
 if(!snapshot)return;
 const s=snapshot.summary;
 $("metrics").innerHTML=[
 metric("Equipment",s.total,"Across 5 simulated sites"),
 metric("Available",s.availability+"%",s.online+" healthy · "+s.warning+" warning","good"),
 metric("Unavailable",s.offline+s.restarting,s.offline+" offline · "+s.restarting+" restarting",s.offline?"critical":"good"),
 metric("Mean temperature",fmt(s.mean_temp)+" °C","Reporting machines only"),
 metric("Reported power",s.power_kw+" kW",s.active_incidents+" unresolved incidents")].join("");
 $("availability").textContent=s.availability+"%";
 const h=snapshot.history, min=Math.max(0,Math.min(95,Math.floor(Math.min(...h.map(p=>p.availability))/5)*5)),max=100, y=v=>130-(v-min)/(max-min)*110;
 const x=i=>45+i*560/Math.max(1,119);
 const points=h.map((p,i)=>x(i+120-h.length)+","+y(p.availability)).join(" ");
 $("chart").innerHTML=[min,min+(100-min)/4,min+(100-min)/2,min+(100-min)*3/4,100].map(v=>'<path d="M45 '+y(v)+' H605" stroke="#293748"/><text x="0" y="'+(y(v)+4)+'" fill="#95a7bb" font-size="10">'+v+'%</text>').join("")+'<polyline fill="none" stroke="#60d6ba" stroke-width="2.5" points="'+points+'"/><circle cx="605" cy="'+y(s.availability)+'" r="4" fill="#60d6ba"/><text x="45" y="150" font-size="10" fill="#95a7bb">−4 min</text><text x="580" y="150" font-size="10" fill="#95a7bb">Now</text>';
 const active=snapshot.incidents.filter(i=>i.status!=="resolved").sort((a,b)=>(a.severity==="critical"?0:1)-(b.severity==="critical"?0:1));
 $("queue-count").textContent=active.length+" ACTIVE";
 $("incidents").innerHTML=active.map(i=>'<div class="incident"><div><b class="'+(i.severity==="critical"?"critical":"warn")+'">'+i.machine+' · '+i.reason+'</b><small>'+i.site+' · #'+i.id+' · '+i.status+' · '+i.opened.slice(11,19)+' UTC</small></div><div class="actions">'+(i.status==="open"?'<button data-ack="'+i.id+'">Ack</button>':'')+'<button data-restart="'+i.machine+'">Restart</button></div></div>').join("")||'<p class="muted">No active incidents.</p>';
 $("events").innerHTML=snapshot.events.slice(0,25).map(e=>'<div class="event"><time>'+e.time.slice(11,19)+'</time>'+e.message+'</div>').join("");
 renderTable();
}
function renderTable(){
 if(!snapshot)return;
 const term=$("search").value.trim().toUpperCase(),site=$("site").value,state=$("state").value;
 const rows=snapshot.machines.filter(m=>m.id.includes(term)&&(!site||m.site===site)&&(!state||m.state===state));
 const pages=Math.max(1,Math.ceil(rows.length/size));page=Math.min(page,pages-1);
 $("result-count").textContent=rows.length+" matching machines";
 $("machines").innerHTML=rows.slice(page*size,(page+1)*size).map(m=>'<tr><td><b>'+m.id+'</b></td><td>'+m.site+'</td><td><span class="pill '+m.state+'">'+m.state+'</span></td><td>'+fmt(m.temp)+'</td><td>'+fmt(m.power)+'</td><td>'+fmt(m.latency)+'</td><td><button data-restart="'+m.id+'" '+(m.state==="restarting"?"disabled":"")+'>Restart</button></td></tr>').join("")||'<tr><td colspan="7">No matching equipment.</td></tr>';
 $("page").textContent=(page+1)+" / "+pages;$("prev").disabled=page===0;$("next").disabled=page>=pages-1;
}
async function refresh(){
 if(busy)return;
 try{
 const response=await fetch("/api/state");if(!response.ok)throw Error("Telemetry unavailable");
 snapshot=await response.json();
 $("connection").textContent="● Live · "+snapshot.time.slice(11,19)+" UTC";
 if(!$("threshold").matches(":focus")&&!$("threshold").dataset.edited)$("threshold").value=snapshot.threshold;
 render();
 }catch(e){$("connection").textContent="● Disconnected";}
}
async function action(path,data){
 if(busy)return;
 busy=true;
 try{
 const response=await fetch("/api/"+path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});
 const result=await response.json();
 if(!response.ok)throw Error(result.error);
 $("notice").textContent="Completed: "+path;
 if(path==="threshold")delete $("threshold").dataset.edited;
 }catch(e){$("notice").textContent="Action failed: "+e.message;}
 finally{busy=false;await refresh();}
}
for(let i=1;i<=5;i++)$("site").add(new Option("Site "+i,"Site "+i));
for(const id of ["search","site","state"])$(id).addEventListener("input",()=>{page=0;renderTable()});
$("prev").onclick=()=>{page--;renderTable()};$("next").onclick=()=>{page++;renderTable()};
$("threshold").oninput=()=>$("threshold").dataset.edited="yes";
$("apply").onclick=()=>{if($("threshold").reportValidity())action("threshold",{value:Number($("threshold").value)})};
$("inject").onsubmit=e=>{e.preventDefault();action("inject",{machine:$("target").value.toUpperCase(),fault:$("fault").value})};
document.addEventListener("click",e=>{const b=e.target.closest("button");if(!b)return;if(b.dataset.restart)action("restart",{machine:b.dataset.restart});if(b.dataset.ack)action("acknowledge",{id:Number(b.dataset.ack)})});
refresh();setInterval(refresh,2000);
