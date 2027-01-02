/* Run the standalone dashboard script against a minimal DOM test harness.
   Browser layout/painting is checked separately on the deployed file. */
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const vm=require("node:vm");
const root=__dirname;
const html=fs.readFileSync(path.join(root,"fashion-returns-dashboard.html"),"utf8");
const data=JSON.parse(html.match(/<script id="data" type="application\/json">([\s\S]*?)<\/script>/)[1]);
const script=html.match(/<script>\s*([\s\S]*?)<\/script>/)[1];
let tests=0,blobText="",downloadName="";
const check=(value,label)=>{assert.ok(value,label);tests++};
class Element {
  constructor(tag,id=""){this.tagName=tag;this.id=id;this.children=[];this.attrs={};this.textContent="";this.value="";this.checked=false;this.disabled=false;this.events={}}
  appendChild(el){this.children.push(el);return el}
  append(...els){els.forEach(el=>this.appendChild(el))}
  replaceChildren(...els){this.children=els}
  setAttribute(k,v){this.attrs[k]=String(v)}
  addEventListener(k,fn){this.events[k]=fn}
  dispatch(k){if(this.events[k])this.events[k]()}
  click(){if(this.tagName==="a")downloadName=this.download;else this.dispatch("click")}
  remove(){}
}
const ids={};for(const m of html.matchAll(/<([\w]+)[^>]*\sid="([^"]+)"/g))ids[m[2]]=new Element(m[1],m[2]);
ids.data.textContent=JSON.stringify(data);
const document={getElementById:id=>ids[id],createElementNS:(_,tag)=>new Element(tag),createElement:tag=>new Element(tag),body:new Element("body")};
const FakeBlob=class{constructor(parts){blobText=parts.join("")}};
const context={document,Intl,Date,Map,Math,Object,JSON,Number,Array,String,Blob:FakeBlob,URL:{createObjectURL:()=>"blob:fixture",revokeObjectURL:()=>{}},setTimeout:fn=>fn(),console};
vm.runInNewContext(script,context,{filename:"dashboard.js"});
const money=n=>new Intl.NumberFormat("en-US",{style:"currency",currency:"USD",maximumFractionDigits:0}).format(n/100);
const total=(rows,k)=>rows.reduce((s,r)=>s+r[k],0);
const format=rows=>(100*total(rows,"returned")/total(rows,"units")).toFixed(1)+"%";
const all=data.cube,mature=all.filter(r=>r.mature);
check(ids.net.textContent===money(total(mature,"net")),"mature revenue");
check(ids.contribution.textContent===money(total(mature,"contribution")),"mature contribution");
check(ids.rate.textContent===format(mature),"mature unit-rate calculation");
check(ids.channelTable.children.length===3,"channel table has three rows");
check(ids.trend.children.some(e=>e.tagName==="polyline"),"series rendered");
check(ids.bridge.children.filter(e=>e.tagName==="rect").length===5,"five-step bridge");
check(ids.categoryChart.children.filter(e=>e.tagName==="rect").length===10,"categories rendered");
check(ids.reasonChart.children.filter(e=>e.tagName==="rect").length===10,"reasons rendered");
check(ids.month.children.length===11 && ids.category.children.length===5&&ids.channel.children.length===3,"selectors initialized");
ids.category.value="Footwear";ids.category.dispatch("change");
ids.channel.value="Web";ids.channel.dispatch("change");
let subset=mature.filter(r=>r.category==="Footwear"&&r.channel==="Web");
check(ids.net.textContent===money(total(subset,"net")),"filtered revenue");
check(ids.rate.textContent===format(subset),"weighted filtered rate");
check(ids.channelTable.children.length===1,"filtered channel row");
check(ids.decision.textContent.includes("Footwear"),"decision follows selection");
ids.download.click();
check(downloadName==="fashion-returns-filtered.csv","download filename");
const csv=blobText.trim().split("\n");
check(csv.length===subset.length+1,"CSV contains filtered cohorts");
const values=csv.slice(1).map(l=>l.split('","').map(s=>s.replace(/^"|"$/g,"")));
const cols=csv[0].split('","').map(s=>s.replace(/^"|"$/g,""));
check(values.every(r=>r[1]==="Footwear"&&r[2]==="Web"),"CSV filter scope");
check(values.reduce((s,r)=>s+Number(r[cols.indexOf("net")]),0)===total(subset,"net"),"CSV matches KPI");
ids.month.value="2026-11";ids.month.dispatch("change");
check(ids.net.textContent==="–"&&ids.download.disabled,"empty immature selection");
ids.recent.checked=true;ids.recent.dispatch("change");
subset=all.filter(r=>r.category==="Footwear"&&r.channel==="Web"&&r.month==="2026-11");
check(ids.net.textContent===money(total(subset,"net")),"immature toggle");
check(ids["maturity-note"].textContent.includes("immature"),"immature warning");
check(ids.pending.textContent===money(total(subset,"pending_refund")),"pending refunds");
check(ids.open.textContent===total(subset,"open_units").toLocaleString("en-US"),"open returns");
ids.month.value="";ids.category.value="";ids.channel.value="";ids.recent.checked=false;ids.recent.dispatch("change");
check(ids.net.textContent===money(total(mature,"net")),"reset filters");
check(ids.qaQuarantine.textContent.includes(String(data.quality.quarantined_sale_lines)),"visible quality counts");
// Save the chart SVG from the actual default chart-building JS for independent static render.
const xml=x=>String(x).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
function serialize(e){
 const attr=Object.entries(e.attrs).map(([k,v])=>` ${k}="${xml(v)}"`).join("");
 return `<${e.tagName}${attr}>${xml(e.textContent)}${e.children.map(serialize).join("")}</${e.tagName}>`;
}
const chart=ids.bridge;chart.setAttribute("xmlns","http://www.w3.org/2000/svg");chart.setAttribute("width","590");chart.setAttribute("height","218");
let inner=chart.children.map(serialize).join("");
let rendered='<svg xmlns="http://www.w3.org/2000/svg" width="590" height="259" viewBox="0 0 590 259" role="img" aria-label="Synthetic fashion retail contribution bridge"><style>text{font-family:Arial,sans-serif}.axis{fill:#667d8a;font-size:11px}.label{fill:#21394a;font-size:12px;font-weight:650}.grid-line{stroke:#e2ebef}.baseline{stroke:#9cb1bf}</style><rect width="590" height="259" fill="white"/><text x="12" y="18" font-size="15" font-weight="700" fill="#17263a">Contribution bridge | USD</text><text x="12" y="34" font-size="11" fill="#586c7a">Mature shipment cohorts, Jan–Sep 2026 · synthetic data</text><g transform="translate(0 41)">'+inner+'</g></svg>';
fs.writeFileSync(path.join(root,"outputs","contribution-bridge.svg"),rendered+"\n");
console.log(`${tests} dashboard logic and DOM-contract checks passed`);
