const fmt = value => new Intl.NumberFormat("fa-IR").format(value ?? 0);
async function getJSON(url){const r=await fetch(url);if(!r.ok)throw new Error("درخواست ناموفق بود ("+r.status+")");return r.json();}
function renderKPIs(data){
 const items=[["درآمد فروش · ریال",fmt(data.revenue_irr)],["فروش",fmt(data.units_sold)+" واحد"],["نرخ ضایعات",fmt(data.scrap_rate_percent)+"٪"],["موجودی آخرین روز",fmt(data.inventory_units_latest_day)+" واحد"]];
 const root=document.querySelector("#kpis");root.replaceChildren();
 for(const [label,value] of items){const card=document.createElement("article");card.className="kpi";const a=document.createElement("span");a.textContent=label;const b=document.createElement("strong");b.textContent=value;card.append(a,b);root.append(card);}
}
function renderTrend(rows){const root=document.querySelector("#trend");root.replaceChildren();if(!rows.length){root.textContent="داده‌ای برای نمایش وجود ندارد.";return;}
 const max=Math.max(...rows.map(x=>Number(x.revenue_irr)||0),1);for(const row of rows){const bar=document.createElement("div");bar.className="bar";bar.style.height=Math.max(4,Math.round(row.revenue_irr/max*100))+"%";bar.title=row.operation_date+": "+fmt(row.revenue_irr)+" ریال";root.append(bar);}}
function renderOperations(rows){const body=document.querySelector("#operations");body.replaceChildren();for(const r of rows){const tr=document.createElement("tr");for(const v of [r.operation_date,r.region,r.product,fmt(r.units_sold),fmt(r.production_units),fmt(r.scrap_units)]){const td=document.createElement("td");td.textContent=String(v??"");tr.append(td);}body.append(tr);}}
async function loadDashboard(){try{const [s,t,o]=await Promise.all([getJSON("/api/summary"),getJSON("/api/trends"),getJSON("/api/operations?limit=12")]);renderKPIs(s);renderTrend(t);renderOperations(o);}catch(e){document.querySelector("#kpis").textContent=e.message;}}
async function ask(question){const out=document.querySelector("#answer");out.textContent="در حال محاسبه…";try{const r=await fetch("/api/analyst",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({question})});if(!r.ok){const d=await r.json().catch(()=>({}));throw new Error(d.detail||"درخواست ناموفق بود ("+r.status+")");}const data=await r.json();out.replaceChildren();const p=document.createElement("p");p.textContent=data.answer||"پاسخی دریافت نشد.";out.append(p);if(data.evidence?.length){const e=document.createElement("div");e.className="evidence";e.textContent="Evidence · "+JSON.stringify(data.evidence[0]);out.append(e);}}catch(e){out.textContent=e.message;}}
document.querySelector("#analyst-form").addEventListener("submit",e=>{e.preventDefault();ask(document.querySelector("#question").value);});
document.querySelectorAll("[data-question]").forEach(b=>b.addEventListener("click",()=>{const q=b.dataset.question;document.querySelector("#question").value=q;ask(q);}));
loadDashboard();
