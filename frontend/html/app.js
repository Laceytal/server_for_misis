const $=s=>document.querySelector(s);
let token=localStorage.token||"", role=localStorage.role||"", favs=[];
const msg=t=>$("#msg").textContent=t||"";
async function api(path,opt={}){
  opt.headers={"Content-Type":"application/json",...(token?{Authorization:"Bearer "+token}:{}),...(opt.headers||{})};
  const r=await fetch(path,opt); let d={}; try{d=await r.json()}catch{}
  if(!r.ok) throw new Error(r.status+": "+(d.detail||"error")); return d;
}
function esc(s){return String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
async function load(){
  const p=new URLSearchParams({q:$("#q").value,category:$("#cat").value});
  const items=await api("/api/products?"+p);
  favs=token?await api("/api/favorites").catch(()=>[]):[];
  $("#grid").innerHTML=items.map(i=>`<div class="card"><h3>${esc(i.name)}</h3>
   <div class="tag">${esc(i.category)} · ${i.min_players}-${i.max_players} игр. · ${i.minutes} мин</div>
   <p>${esc(i.description)}</p><b>${i.price} ₽</b><br>
   ${token?`<button data-fav="${i.id}">${favs.includes(i.id)?"★ В избранном":"☆ В избранное"}</button>`:""}
   ${role==="admin"?`<button data-del="${i.id}">Удалить</button>`:""}</div>`).join("");
}
function ui(){ $("#bOut").hidden=!token; $("#bLogin").hidden=!!token; $("#bReg").hidden=!!token;
  $("#login").hidden=$("#pw").hidden=!!token; $("#admin").hidden=role!=="admin"; $("#who").textContent=token?"вы вошли ("+role+")":""; }
const wrap=f=>async(...a)=>{try{msg();await f(...a)}catch(e){msg(e.message)}};
$("#bLogin").onclick=wrap(async()=>{const d=await api("/api/auth/login",{method:"POST",body:JSON.stringify({login:$("#login").value,password:$("#pw").value})});
  token=localStorage.token=d.token; role=localStorage.role=d.role; ui(); load();});
$("#bReg").onclick=wrap(async()=>{await api("/api/auth/register",{method:"POST",body:JSON.stringify({login:$("#login").value,password:$("#pw").value})});msg("Регистрация успешна, войдите");});
$("#bOut").onclick=wrap(async()=>{await api("/api/auth/logout",{method:"POST"}).catch(()=>{});token=role="";localStorage.clear();ui();load();});
$("#q").oninput=$("#cat").onchange=wrap(load);
$("#grid").onclick=wrap(async e=>{const f=e.target.dataset.fav,d=e.target.dataset.del;
  if(f){await api("/api/favorites/"+f,{method:favs.includes(+f)?"DELETE":"PUT"});}
  if(d){await api("/api/products/"+d,{method:"DELETE"});} load();});
$("#f").onsubmit=wrap(async e=>{e.preventDefault();const o=Object.fromEntries(new FormData(e.target));
  for(const k of["min_players","max_players","minutes","price"])o[k]=+o[k];
  await api("/api/products",{method:"POST",body:JSON.stringify(o)});e.target.reset();load();});
ui(); wrap(load)();
