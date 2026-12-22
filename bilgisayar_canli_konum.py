"""Yerel bitirme projesi: BLE RSSI ile bilgisayar konum tahmini.
Her calistirmada HTML'deki yonetilen kod blogunu kalici olarak gunceller.
python bilgisayar_canli_konum.py --entegre  # sadece HTML guncelle, cik
python bilgisayar_canli_konum.py --demo     # HTML guncelle, sabit demo sunucusu
python bilgisayar_canli_konum.py            # HTML guncelle, gercek BLE taramasi
"""
import argparse
import asyncio
from collections import deque
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import hashlib
import os
import tempfile
import shutil
import math
from pathlib import Path
import re
import statistics
import threading
import time
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
HTML = "Bluetooth_Mesh_3B_Kontrol_Paneli.html"
MAX_AGE = 6.0
IDS = [f"NODE_{i:02d}" for i in range(1, 8)]

# Yalnizca bu sinirlar arasindaki kod sonraki surumlerde otomatik yenilenir.
BEGIN = "// === PC_CANLI_KONUM: BASLANGIC ==="
END = "// === PC_CANLI_KONUM: BITIS ==="

# Mevcut modelin module script'i icinde kalici olarak calisir.
JS = r"""
// BILGISAYAR CANLI KONUM - prototip
{
    const MAX_AGE = 6;
    const REF_RSSI = -59; // 1 m varsayimi; saha kalibrasyonu gerekir.
    const PATH_N = 2.4;
    const PC_HEIGHT = 1.0;
    // Dosya, Live Server ve GitHub Pages: acikca etiketli sabit demo.
    // 8765'teki yerel Python sunucusundan veri kaybolursa DEMO'ya gecme.
    const localApi = ["http:","https:"].includes(location.protocol) &&
        ["127.0.0.1","localhost","[::1]"].includes(location.hostname) && location.port==="8765";
    let pcSource = null, pcPosition = null, pcDemo = !localApi;
    let pcPaused = false, pcDemoPoint = null, pcDemoGraph = null;
    let pcPending = null, pcLastObservation = "", pcRouteDecision = null;
    const MOVE_THRESHOLD = 1.0, CONFIRM_RADIUS = 0.75, CONFIRM_COUNT = 3;
    let pcLastSignature = "", pcLastGraph = null, pcStatus = "Sunucu bekleniyor";
    let pcLastFire = null;

    const panel = document.createElement("div");
    panel.style.cssText = "padding:12px;margin:10px 0;background:#102138;border:1px solid #4c7297;border-radius:8px;color:#e5eef9;white-space:pre-line;font-size:13px";
    const title = document.createElement("strong");
    title.textContent = "Bilgisayar konumu | RSSI tahmini";
    const status = document.createElement("div");
    status.style.margin = "8px 0";
    status.textContent = pcDemo ? "DEMO - sabit konum; gerçek BLE ölçümü yok.\nÖnce 3B modelini yükle." : pcStatus;
    const pause = document.createElement("button");
    pause.textContent = "Takibi durdur";
    pause.style.cssText = "padding:7px 10px;margin-top:6px";
    const note = document.createElement("div");
    note.textContent = "Zemin kat varsayımı. Gerçek tahliye yönlendirmesi değildir; kalibrasyon ve bina testi gerekir.";
    note.style.cssText = "font-size:12px;color:#fbbf24;margin-top:8px";
    const demoSelect = document.createElement("button");
    demoSelect.textContent = "Demo kişi konumunu seç";
    demoSelect.style.cssText = "padding:7px 10px;margin:6px 0 0 6px";
    demoSelect.hidden = !pcDemo;
    demoSelect.onclick = ()=>{
        if(!pcDemo || !loaded || !rotaAglar[0])return;
        changeFloor(0);topView();selectMode("person");
        log("Zemin katta yürünebilir bir noktaya tıklayın.");
    };
    panel.append(title,status,pause,demoSelect,note);
    $("auto-route-info").before(panel);

    function anchors() {
        return Array.from({length:7},(_,i)=>{
            const z = "Z"+(i+1), node=nodes[z];
            if (!node || node.floor!==0 || !Array.isArray(node.xyz) ||
                !node.xyz.every(Number.isFinite)) return null;
            return {id:"NODE_"+String(i+1).padStart(2,"0"),xyz:node.xyz};
        }).filter(Boolean);
    }
    function prediction(a, x, y) {
        const d=Math.max(1,Math.hypot(x-a.xyz[0],y-a.xyz[1],PC_HEIGHT-a.xyz[2]));
        return REF_RSSI-10*PATH_N*Math.log10(d);
    }
    function noncollinear(list) {
        for(let i=0;i<list.length;i++)for(let j=i+1;j<list.length;j++)for(let k=j+1;k<list.length;k++){
            const [a,b,c]=[list[i].xyz,list[j].xyz,list[k].xyz];
            if(Math.abs((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))>2) return true;
        }
        return false;
    }
    function estimate(ag, measurements) {
        if(measurements.length<3 || !noncollinear(measurements)) return null;
        let best=null, error=Infinity;
        // Yürünebilir hücrelerde RSSI modeline en iyi uyan noktayı ara.
        // Kare hata yerine büyük sapmalara dayanıklı Huber kaybı.
        const scores=[];
        for(const [id,c] of ag.cells) {
            if(!c.adj.length)continue;
            let loss=0;
            for(const a of measurements) {
                const e=Math.abs(a.rssi-prediction(a,c.x,c.y));
                loss += e<=6 ? e*e : 12*e-36;
            }
            const v=loss/measurements.length;
            scores.push({id,c,v});
            if(v<error){error=v;best={id,c};}
        }
        if(!best || Math.sqrt(error)>12) return null;
        // Yakın skor veren uzak hücreler varsa çözüm belirsizdir.
        if(scores.some(s=>s.v<=error+2.25 &&
            Math.hypot(s.c.x-best.c.x,s.c.y-best.c.y)>5))return null;
        return {id:best.id,x:best.c.x,y:best.c.y,z:ag.z,residual:Math.sqrt(error)};
    }
    function renderPosition(p, message) {
        const changed = pcPosition?.id !== p?.id || (!!person !== !!p) || (!!pcPosition !== !!p);
        pcPosition=p;
        pcStatus=message;
        status.textContent=(pcDemo?"DEMO - sabit konum; gerçek BLE ölçümü yok\n":"CANLI - gerçek BLE taraması\n")+message;
        person = p ? {xyz:[p.x,p.y,p.z],floor:0,source:pcDemo?"demo_sabit":"bilgisayar_rssi"} : null;
        $("person-info").textContent=p
            ? (pcDemo?"Demo kişi: ":"Bilgisayar (tahmini): ")+p.x.toFixed(2)+", "+p.y.toFixed(2)+" | Zemin kat"
            : "Bilgisayar: konum belirlenemedi";
        if(changed) {drawMarkers();rotaGuncelle();}
    }

    function resetPending(){
        pcPending=null;pcLastObservation="";
    }
    // Yalnızca birkaç tutarlı ve yeni ölçümden sonra anlamlı yer değişikliği kabul edilir.
    function stabilise(candidate, observation){
        if(!candidate){resetPending();return null;}
        if(!pcPosition){resetPending();return candidate;}
        const distance=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
        if(distance(candidate,pcPosition)<MOVE_THRESHOLD){
            resetPending();return pcPosition;
        }
        if(observation===pcLastObservation)return pcPosition;
        pcLastObservation=observation;
        if(!pcPending||distance(candidate,pcPending.first)>CONFIRM_RADIUS){
            pcPending={first:candidate,count:1};
        }else{
            pcPending.count++;
        }
        if(pcPending.count>=CONFIRM_COUNT){resetPending();return candidate;}
        return pcPosition;
    }

    // Üst/alt ayrımı yürünebilir zemin ağının Y sınırlarının orta noktasıdır.
    // Modelde büyük Y üstteki yangın merdivenine, küçük Y ana çıkışa karşılık gelir.
    function bolgeKarari(ag, anaKapi, yanginKapisi, yangin){
        if(!ag||!yangin||!Number.isFinite(yangin[1]))return null;
        const ana=anaKapi.map(id=>ag.cells.get(id)).filter(Boolean);
        const acil=yanginKapisi.map(id=>ag.cells.get(id)).filter(Boolean);
        // Kapılar bulunamazsa yanlış yön varsayma.
        if(!ana.length||!acil.length)return null;
        const anaY=ana.reduce((n,c)=>n+c.y,0)/ana.length;
        const acilY=acil.reduce((n,c)=>n+c.y,0)/acil.length;
        if(anaY===acilY)return null;
        let minY=Infinity,maxY=-Infinity;
        for(const c of ag.cells.values()){
            if(!c.adj.length||!Number.isFinite(c.y))continue;
            minY=Math.min(minY,c.y);maxY=Math.max(maxY,c.y);
        }
        if(!Number.isFinite(minY)||maxY<=minY)return null;
        const orta=(minY+maxY)/2;
        const ust=(yangin[1]-orta)*Math.sign(acilY-anaY)>=0;
        return {ust,orta,ana:ust,hedef:ust?"Ana çıkış (alt)":"Yangın merdiveni (üst)"};
    }
    const oldDoorChoice=rotaKapisiSec;
    function solveOneExit(ag,baslangic,anaKapi,yanginKapisi,yangin,ana){
        // Eski çözücünün yangın yarıçapı, kapı mesafesi ve duvar denetimleri korunur.
        const result=oldDoorChoice(ag,baslangic,ana?anaKapi:[],ana?[]:yanginKapisi,yangin);
        return result&&result.ana===ana?result:null;
    }
    rotaKapisiSec=function(ag,baslangic,anaKapi,yanginKapisi,yangin){
        const preferred=bolgeKarari(ag,anaKapi,yanginKapisi,yangin);
        pcRouteDecision=preferred;
        if(!preferred)return null;
        // İlk tercih: yangının karşı yarısındaki kapı.
        const result=solveOneExit(ag,baslangic,anaKapi,yanginKapisi,yangin,preferred.ana);
        if(result)return result;
        // Yalnızca modelde gerçekten ulaşılabiliyorsa ikinci çıkışı dene.
        const alternative=solveOneExit(ag,baslangic,anaKapi,yanginKapisi,yangin,!preferred.ana);
        if(alternative){
            pcRouteDecision={...preferred,ana:alternative.ana,fallback:true,
                hedef:alternative.ana?"Ana çıkış (alt)":"Yangın merdiveni (üst)"};
            return alternative;
        }
        return null;
    };

    // Modelde bir çıkışa bağlı olmayan (ör. asansör içi) hücreler demo
    // konumu olarak seçilmesin; gerçek konum tahmini ise değiştirilmez.
    const connectedDemoCache=new WeakMap();
    function connectedDemoCells(ag){
        if(connectedDemoCache.has(ag))return connectedDemoCache.get(ag);
        const {anaKapi,yanginKapisi}=rotaZeminHedefleri(ag);
        const queue=[...new Set([...anaKapi,...yanginKapisi])], seen=new Set(queue);
        for(let i=0;i<queue.length;i++){
            const c=ag.cells.get(queue[i]);
            if(!c)continue;
            for(const next of c.adj)if(!seen.has(next)){seen.add(next);queue.push(next);}
        }
        connectedDemoCache.set(ag,seen);
        return seen;
    }

    // Eski elle/rastgele kişi seçimi artık gerçek konumu ezemez.
    const oldSetTarget=setTarget;
    setTarget=function(point,kat){
        if(mode==="person"){
            if(!pcDemo){log("Kişi, bilgisayarın RSSI verisiyle belirleniyor.");return;}
            const ag=rotaAglar[0];
            if(kat!==0||!ag){log("Demo kişiyi zemin katta seçin.");return;}
            const id=rotaEnYakin(ag,point,0.40), c=ag.cells.get(id);
            if(!c||!c.adj.length||!connectedDemoCells(ag).has(id)){log("Çıkış ağına bağlı bir koridor ya da oda noktası seçin.");return;}
            pcDemoGraph=ag;pcLastGraph=ag;
            pcDemoPoint={id,x:c.x,y:c.y,z:ag.z};
            pcPaused=false;pause.textContent="Takibi durdur";
            renderPosition(pcDemoPoint,demoStatus(pcDemoPoint));
            selectMode("inspect");return;
        }
        return oldSetTarget(point,kat);
    };
    // Sanal LED'ler yalnızca iki çıkış kapısına aittir.
    // Yeşil, yangın kuralına göre seçilen ve Dijkstra ile doğrulanmış kapıdır.
    let pcLedRoute=null;
    const ledGroup=new THREE.Group();
    ledGroup.visible=false;
    scene.add(ledGroup);

    const ledPanel=document.createElement("details");
    ledPanel.open=true;
    ledPanel.style.cssText="margin:10px 0;padding:10px;background:#102138;border:1px solid #4c7297;border-radius:8px;color:#e5eef9;font-size:13px";
    const ledTitle=document.createElement("summary");
    ledTitle.style.cssText="cursor:pointer;font-weight:600";
    ledTitle.textContent="Sanal çıkış LED'leri";
    const ledRows=[];
    ledPanel.append(ledTitle);
    for(const doorName of ["Ana çıkış","Yangın merdiveni"]){
        const row=document.createElement("div"), lamp=document.createElement("span"),
            name=document.createElement("strong"), value=document.createElement("span");
        row.style.cssText="display:flex;align-items:center;gap:8px;padding:9px 0;border-top:1px solid #30435a";
        lamp.style.cssText="width:12px;height:12px;border-radius:50%;background:#64748b;flex:0 0 12px";
        name.style.flex="1";
        name.textContent=doorName;
        value.textContent="Bekliyor";value.style.color="#94a3b8";
        row.append(lamp,name,value);ledPanel.append(row);ledRows.push({lamp,value});
    }
    const ledNote=document.createElement("div");
    ledNote.style.cssText="color:#a8b9cd;font-size:12px;margin-top:6px";
    ledNote.textContent="Simülasyon · fiziksel LED komutu gönderilmez.";
    ledPanel.append(ledNote);
    $("auto-route-info").before(ledPanel);

    function ledVisibility(){
        ledGroup.visible=loaded&&(floor===0||floor===4);
    }
    function ledClear(){
        for(const item of [...ledGroup.children]){
            ledGroup.remove(item);
            item.geometry?.dispose();
            item.material?.map?.dispose();
            item.material?.dispose();
        }
    }
    // Önceki çıkış etiketleri yerine LED ile uyumlu, çakışmayan etiket kullan.
    const oldDoorLabel=rotaEtiket;
    rotaEtiket=function(parent,x,y,z,label,color){
        if(label==="ANA ÇIKIŞ"||label==="ACİL ÇIKIŞ")return;
        return oldDoorLabel.apply(this,arguments);
    };

    const LED_STYLE={
        green:{hex:0x22e55e,css:"#22e55e",text:"ÇIKIŞ"},
        red:{hex:0xff3c4b,css:"#ff5662",text:"KULLANMA"},
        unknown:{hex:0xf59e0b,css:"#fbbf24",text:"ROTA BELİRSİZ"},
        off:{hex:0x64748b,css:"#94a3b8",text:"Bekliyor"}
    };
    function doorLamp(ag,point,style,name,offset){
        const z=ag.z+2.5;
        // Koyu çerçeve + dikkat çeken renkli yuvarlak LED.
        for(const [radius,color,opacity,order] of [
            [0.70,style.hex,0.20,1003],
            [0.49,0x172130,1,1004],
            [0.37,style.hex,1,1005],
        ]){
            const lamp=new THREE.Mesh(new THREE.SphereGeometry(radius,24,16),
                new THREE.MeshBasicMaterial({color,transparent:opacity<1,opacity,depthTest:false,depthWrite:false}));
            lamp.position.set(point.x,point.y,z);
            lamp.renderOrder=order;
            ledGroup.add(lamp);
        }
        oldDoorLabel(ledGroup,point.x,point.y+offset,z+0.20,name,style.css);
        const label=ledGroup.children[ledGroup.children.length-1];
        if(label?.material){label.material.depthTest=false;label.material.depthWrite=false;label.renderOrder=1006;}
    }
    function updateVirtualLeds(){
        ledClear();
        const ag=loaded?rotaAglar[0]:null;
        const hot=fire&&fire.floor===0;
        const doors=ag?rotaZeminHedefleri(ag):{anaKapi:[],yanginKapisi:[]};
        const ids=[doors.anaKapi,doors.yanginKapisi];
        const endpoint=pcLedRoute?.ag===ag&&pcLedRoute?.path?.length?pcLedRoute.path[pcLedRoute.path.length-1]:null;
        // Sadece gerçekten ulaşılan kapı yeşil; en yakın kapı tahmini kullanılmaz.
        const reached=ids.map(list=>Boolean(endpoint&&list.some(id=>{
            const c=ag.cells.get(id);
            return c&&Math.hypot(c.x-endpoint.x,c.y-endpoint.y)<1e-5;
        })));
        const active=Boolean(hot&&person&&pcRouteDecision&&reached.filter(Boolean).length===1&&
            reached[pcRouteDecision.ana?0:1]);
        const points=ids.map(list=>list.map(id=>ag.cells.get(id)).find(Boolean));
        for(let i=0;i<2;i++){
            const state=!hot?"off":!active?"unknown":reached[i]?"green":"red";
            const style=LED_STYLE[state], row=ledRows[i];
            row.lamp.style.background=style.css;
            row.lamp.style.boxShadow=state==="off"?"none":"0 0 9px "+style.css;
            row.value.style.color=style.css;
            row.value.textContent=!points[i]?"Kapı konumu yok":style.text;
            if(points[i]){
                // Etiketi kapı LED'inden içeri doğru kaydır, üstten görünüşte örtüşmesin.
                const offset=points[1-i]&&points[1-i].y<points[i].y?-0.95:0.95;
                doorLamp(ag,points[i],style,i===0?"ANA ÇIKIŞ":"ACİL ÇIKIŞ",offset);
            }
        }
        ledTitle.textContent="Sanal çıkış LED'leri";
        ledNote.textContent=!hot?"Yangın senaryosu bekleniyor.":!active?"Sarı: modelde doğrulanmış rota yok. Güvenli çıkış varsayılmadı.":"Yeşil: hesaplanan çıkış · Kırmızı: seçilmeyen çıkış.";
        ledNote.textContent+=" Simülasyon; fiziksel LED komutu gönderilmez.";
        ledVisibility();
    }

    const oldLedDraw=rotaCiz;
    rotaCiz=function(parent,ag,path,label){
        const result=oldLedDraw.apply(this,arguments);
        if(ag===rotaAglar[0]&&Array.isArray(path)&&path.length)pcLedRoute={ag,path};
        return result;
    };
    const oldLedVisibility=rotaGorunurluk;
    rotaGorunurluk=function(){
        oldLedVisibility.apply(this,arguments);ledVisibility();
    };
    const oldRoute=rotaGuncelle;
    rotaGuncelle=function(){
        if(!pcPosition || pcPaused || !loaded || pcLastGraph!==rotaAglar[0]){
            person=null;
        }else{
            person={xyz:[pcPosition.x,pcPosition.y,pcPosition.z],floor:0,source:pcDemo?"demo_sabit":"bilgisayar_rssi"};
        }
        pcRouteDecision=null;
        pcLedRoute=null;
        ledClear();
        oldRoute();
        const info=$("auto-route-info");
        if(!person && fire)info.textContent="Bilgisayar konumu belirsiz. Rota çizilmiyor.";
        if(person && fire && fire.floor===0 && rotaAglar[0]){
            const ag=rotaAglar[0], {anaKapi,yanginKapisi}=rotaZeminHedefleri(ag);
            const decision=bolgeKarari(ag,anaKapi,yanginKapisi,fire.xyz);
            if(decision){
                const rule="Yangın: "+(decision.ust?"üst":"alt")+" yarı | "+
                    (pcLedRoute&&pcRouteDecision?"Hedef: "+pcRouteDecision.hedef+
                        (pcRouteDecision.fallback?" (öncelikli çıkışa rota bulunamadı)":""):"Öncelik: "+decision.hedef);
                info.textContent=info.textContent
                    .replace(/Ana çıkış: uygun ve model risk skoru daha düşük veya eşit\./g,rule)
                    .replace(/Acil çıkış: ana çıkış riskli, ulaşılamıyor veya rota riski daha yüksek\./g,rule)
                    .replace(/İki kapı da modelde ulaşılamıyor\./g,"İki çıkışa da modelde uygun rota bulunamadı.");
                if(!info.textContent.includes(rule))info.textContent+="\n"+rule;
            }
        }
        if(info && !info.textContent.includes("Gerçek tahliye"))info.textContent += "\nSimülasyon; gerçek tahliye yönlendirmesi değildir.";
        updateVirtualLeds();
    };
    // Gösterim senaryolarında kişi sabit kalır; yalnızca karşı yarısındaki
    // kapıya ulaşan bir Dijkstra rotası doğrulanmış yangın noktaları seçilir.
    function chooseDemoFire(ag,position,lastFire){
        if(!position||!ag.cells.has(position.id))return null;
        const {anaKapi,yanginKapisi}=rotaZeminHedefleri(ag);
        const candidates=[...ag.cells.entries()].filter(([id,c])=>c.adj.length &&
            id!==lastFire && Math.hypot(c.x-position.x,c.y-position.y)>ROTA_YANGIN+0.25);
        // Kısmi Fisher-Yates: farklı adayları rastgele sırayla, sınırlı sayıda sına.
        const max=Math.min(100,candidates.length);
        for(let i=0;i<max;i++){
            const j=i+Math.floor(Math.random()*(candidates.length-i));
            [candidates[i],candidates[j]]=[candidates[j],candidates[i]];
            const [id,c]=candidates[i], xyz=[c.x,c.y,ag.z];
            const decision=bolgeKarari(ag,anaKapi,yanginKapisi,xyz);
            if(!decision)continue;
            const result=solveOneExit(ag,position.id,anaKapi,yanginKapisi,xyz,decision.ana);
            if(result)return {id,c,xyz,decision};
        }
        return null;
    }
    $("random-fire").textContent="Rastgele Yangın Oluştur";
    $("random-fire").onclick=()=>{
        if(!loaded||!rotaAglar[0]){log("Önce OBJ modelini yükle.");return;}
        const ag=rotaAglar[0];
        if(!pcPosition||pcPaused||pcLastGraph!==ag){
            $("random-fire-info").textContent="Önce kişinin zemin kat konumunu belirleyin.";
            return;
        }
        const chosen=chooseDemoFire(ag,pcPosition,pcLastFire);
        if(!chosen){
            $("random-fire-info").textContent="Karşı çıkışa doğrulanmış rota veren yeni yangın senaryosu bulunamadı. Önceki senaryo korunuyor.";
            return;
        }
        pcLastFire=chosen.id;
        fire={xyz:chosen.xyz,floor:0,source:"rastgele_simulasyon",createdAt:new Date().toISOString()};
        const t="Yangın: Zemin kat | "+fire.xyz.map(n=>n.toFixed(2)).join(", ");
        $("fire-info").textContent=t;
        $("random-fire-info").textContent=t+"\n"+(chosen.decision.ust?"Üst yarı → Ana çıkış":"Alt yarı → Yangın merdiveni")+
            "\nKişi: "+(pcDemo?"sabit demo konumu.":"bilgisayarın canlı konum tahmini.");
        selectMode("inspect");changeFloor(0);topView();drawMarkers();rotaGuncelle();
    };
    $("clear-fire").onclick=()=>{
        fire=null;
        $("fire-info").textContent="Yangın: seçilmedi";
        $("random-fire-info").textContent="Yangın senaryosu sıfırlandı.";
        drawMarkers();rotaGuncelle();
    };
    const clearPerson=$("auto-route-clear-person");
    if(clearPerson){clearPerson.textContent="Bilgisayar Takibini Durdur";clearPerson.onclick=()=>{pcPaused=true;pause.textContent="Takibi başlat";renderPosition(null,"Takip durduruldu.");};}
    pause.onclick=()=>{
        pcPaused=!pcPaused;
        pause.textContent=pcPaused?"Takibi başlat":"Takibi durdur";
        pcLastSignature="";resetPending();
        if(pcPaused)renderPosition(null,"Takip durduruldu.");
    };

    // Eski panel bu sunucuda bağlantı değil, reklam sinyali gösterir.
    const oldBlePanel=blePanelGuncelle;
    blePanelGuncelle=function(){
        oldBlePanel();
        const cards=document.querySelectorAll("#ble-list .ble-status");
        for(const card of cards)if(card.textContent.includes("BAĞLI"))card.textContent="● SİNYAL VAR";
        const count=document.getElementById("ble-count");
        if(pcDemo){
            const feed=document.getElementById("ble-feed");
            if(feed)feed.textContent="● DEMO · gerçek BLE ölçümü yok";
        }
        if(count)count.textContent=(pcDemo?"DEMO | ":"")+Object.values(bluetoothDurumlari).filter(d=>
            d.durum==="AKTIF"&&Number.isFinite(d.rssi_zaman)&&Date.now()/1000-d.rssi_zaman<=MAX_AGE).length+" / 7 sinyal";
    };
    // Eski sayfanin BLE yoklamasi statik modda ag istegi yapmasin.
    // Bir kez daha zamanlayici calismis olabilir; sonraki yoklamalar asagida durur.
    const oldBluetoothPoll=bluetoothGuncelle;
    bluetoothGuncelle=function(){
        if(!localApi){bluetoothDurumlari={};bleApiOk=false;blePanelGuncelle();drawMarkers();return;}
        return oldBluetoothPoll();
    };
    const oldBleColor=bluetoothRengi;
    bluetoothRengi=function(id){
        const a=anchors().find(v=>"Z"+Number(v.id.slice(-2))===id);
        if(!a)return oldBleColor(id);
        const d=bluetoothDurumlari[a.id];
        if(pcDemo||!bleApiOk||!d)return 0x64748b;
        return d.durum==="AKTIF" && Number.isFinite(d.rssi_zaman) &&
            Date.now()/1000-d.rssi_zaman<=MAX_AGE ? 0x22c55e : 0xef4444;
    };

    function demoStatus(p){
        return "X: "+p.x.toFixed(2)+" m | Y: "+p.y.toFixed(2)+" m\nKişi sabit. Konumu yalnızca elle değiştirin.";
    }
    function fixedDemoPoint(ag){
        if(pcDemoGraph===ag&&pcDemoPoint)return pcDemoPoint;
        pcDemoGraph=ag;pcDemoPoint=null;
        // Önceki demo gibi zamanla ilerleme yok. Koridorun orta noktasını bir kez seç.
        const {anaKapi,yanginKapisi}=rotaZeminHedefleri(ag);
        let c=null;
        if(anaKapi.length&&yanginKapisi.length){
            const path=rotaYol(ag,rotaCoz(ag,yanginKapisi,null),anaKapi[0]);
            if(path.length)c=path[Math.floor(path.length/2)];
        }
        if(!c){
            const reachable=connectedDemoCells(ag);
            const entry=[...ag.cells.entries()].find(([id,p])=>p.adj.length&&reachable.has(id));
            if(entry)c=entry[1];
        }
        if(c){
            const id=[...ag.cells.entries()].find(([,p])=>p===c)?.[0];
            if(id!==undefined)pcDemoPoint={id,x:c.x,y:c.y,z:ag.z};
        }
        return pcDemoPoint;
    }
    async function tick() {
        try{
            if(localApi){
                const response=await fetch("/api/pc-konum",{cache:"no-store",signal:AbortSignal.timeout(2500)});
                if(!response.ok)throw Error("API erişilemiyor");
                pcSource=await response.json();
                if(!pcSource||typeof pcSource.demo!=="boolean"||!pcSource.nodes)throw Error("Geçersiz API yanıtı");
            }else{
                pcSource={demo:true,nodes:{},error:null};
            }
            const wasDemo=pcDemo;
            pcDemo=pcSource.demo===true;
            demoSelect.hidden=!pcDemo;
            if(wasDemo!==pcDemo){pcPosition=null;pcLastSignature="";pcDemoGraph=null;pcDemoPoint=null;resetPending();}
            if(pcPaused)return;
            if(!loaded||!rotaAglar[0]){pcLastGraph=null;pcLastSignature="";renderPosition(null,"Önce 3B modelini yükle.");return;}
            const ag=rotaAglar[0], list=anchors();
            if(pcLastGraph!==ag){pcLastGraph=ag;pcLastSignature="";pcPosition=null;resetPending();}
            if(pcDemo){
                const p=fixedDemoPoint(ag);
                renderPosition(p,p?demoStatus(p):"Yürünebilir demo konumu yok.");
                return;
            }
            if(list.length!==7){resetPending();renderPosition(null,"Modelde Z1-Z7 koordinatları eksik.");return;}
            let measurements=list.map(a=>{
                const d=pcSource.nodes[a.id];
                return d&&Number.isFinite(d.rssi)&&Number.isFinite(d.age)&&d.age<=MAX_AGE&&
                    d.rssi>=-110&&d.rssi<=-20&&Number.isFinite(d.rssi_zaman) ? {...a,rssi:d.rssi,stamp:d.rssi_zaman} : null;
            }).filter(Boolean);
            if(pcSource.error){resetPending();renderPosition(null,"Bluetooth hatası: "+pcSource.error);return;}
            if(measurements.length<3){pcLastSignature="";resetPending();renderPosition(null,
                measurements.length+"/7 güncel sinyal. En az 3 farklı Bluetooth gerekiyor.");return;}
            const signature=measurements.map(a=>a.id+":"+a.rssi.toFixed(2)+":"+a.stamp).join("|");
            if(signature===pcLastSignature && pcPosition)return;
            pcLastSignature=signature;
            const candidate=estimate(ag,measurements);
            if(!candidate){resetPending();renderPosition(null,measurements.length+"/7 sinyal; tahmin tutarsız veya belirsiz. Rota yok.");return;}
            const p=stabilise(candidate,signature);
            renderPosition(p,measurements.length+"/7 sinyal | X: "+p.x.toFixed(2)+" m | Y: "+p.y.toFixed(2)+" m\n"+
                (pcPending?"Hareket doğrulanıyor; son kararlı tahmin.":"Konum kararlı.")+
                " | "+new Date().toLocaleTimeString("tr-TR")+" | Kalibre edilmemiş");
        }catch(e){
            pcLastSignature="";resetPending();
            if(!pcPaused)renderPosition(null,"Konum sunucusuna ulaşılamıyor. Rota yok.");
        }finally{setTimeout(tick,1000);}
    }
    tick();
}
"""

def inject(html):
    """Insert or replace only the managed block; do not touch surrounding HTML."""
    required = ["function rotaGuncelle(", "function rotaZeminHedefleri(",
                "function rotaCoz(", "function rotaYol(", "function setTarget(",
                "function rotaKapisiSec(", "function rotaEnYakin(",
                "function rotaCiz(", "function rotaEtiket(", "function rotaGorunurluk(", "function rotaMesafe(", "const ROTA_YANGIN",
                "function bluetoothRengi(", "function blePanelGuncelle(",
                "function bluetoothGuncelle(", "function drawMarkers(", "rotaAglar"]
    modules = list(re.finditer(
        r'<script\b[^>]*\btype\s*=\s*["\']module["\'][^>]*>(.*?)</script\s*>',
        html, re.I|re.S))
    matches=[m for m in modules if all(item in m.group(1) for item in required)]
    if len(matches)!=1 or 'id="auto-route-info"' not in html:
        raise ValueError("HTML uyumsuz veya module script belirsiz. Kaynak dosya korunuyor.")
    module=matches[0]
    content=module.group(1)
    newline="\r\n" if "\r\n" in html else "\n"
    block=newline.join((BEGIN, JS.strip().replace("\n",newline), END))
    n_begin=html.count(BEGIN)
    n_end=html.count(END)
    if n_begin or n_end:
        if n_begin!=1 or n_end!=1:
            raise ValueError("Entegrasyon isaretleri yinelenmis veya eksik. Dosya korunuyor.")
        start=html.index(BEGIN)
        end=html.index(END)+len(END)
        if not(module.start(1)<=start<end<=module.end(1)):
            raise ValueError("Entegrasyon blogu module script disinda.")
        return html[:start]+block+html[end:]
    if "BILGISAYAR CANLI KONUM - prototip" in content:
        raise ValueError("Eski, isaretsiz konum kodu var. Cift ekleme yapilmadi.")
    end=module.end(1)
    return html[:end]+newline+block+newline+html[end:]


def decode_html(raw):
    has_bom=raw.startswith(b"\xef\xbb\xbf")
    return raw.decode("utf-8-sig"),has_bom


def integrate_file(path, optional=False):
    """Atomic, backed-up update; permissions and line endings preserved."""
    if optional and not path.exists():
        print(f"{path.name} mevcut degil; atlandi.",flush=True)
        return False
    raw=path.read_bytes()
    html,bom=decode_html(raw)
    try:
        updated=inject(html)
    except ValueError:
        if optional:
            print(f"{path.name} ayni kontrol paneli olarak dogrulanamadi; dokunulmadi.",flush=True)
            return False
        raise
    result=updated.encode("utf-8-sig" if bom else "utf-8")
    if result==raw:
        print(f"{path.name} zaten guncel.",flush=True)
        return False
    # Yedekler Git klasoru disinda tutulur, yanlislikla push edilmez.
    cache_root=Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "BluetoothTahliyeYedek"
    project_key=hashlib.sha256(str(path.parent.resolve()).encode()).hexdigest()[:12]
    backup_dir=cache_root/project_key
    backup_dir.mkdir(parents=True,exist_ok=True)
    backup=backup_dir/f"{path.stem}_{time.time_ns()}{path.suffix}.bak"
    backup.write_bytes(raw)
    fd,tmp=tempfile.mkstemp(prefix="."+path.name+".", suffix=".tmp",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as handle:
            handle.write(result)
            handle.flush()
            os.fsync(handle.fileno())
        shutil.copymode(path,tmp)
        # Kullanici dosyayi bu arada degistirdiyse ustune yazma.
        if path.read_bytes()!=raw:
            raise RuntimeError(f"{path.name} es zamanli degisti; tekrar calistirin.")
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    print(f"{path.name} kalici guncellendi. Yedek: {backup}",flush=True)
    return True


def integrate_project(root):
    integrate_file(root/HTML)
    # GitHub Pages tam bir kontrol paneli kopyasi ise ayni yonetilen blogu yenile.
    # Ozel ana sayfa veya yonlendirme dosyasi ise asla ustune yazma.
    integrate_file(root/"index.html",optional=True)


class Tracker:
    def __init__(self, addresses, demo=False):
        self.addresses = {addr.upper(): nid for nid, addr in addresses.items()}
        self.samples = {nid: deque(maxlen=31) for nid in addresses}
        self.names = {}
        self.lock = threading.Lock()
        self.demo = demo
        self.error = None

    def receive(self, device, adv):
        nid = self.addresses.get(device.address.upper())
        rssi = adv.rssi
        if nid is None or not isinstance(rssi, (float,int)) or not math.isfinite(rssi) or not -110 <= rssi <= -20:
            return
        with self.lock:
            self.samples[nid].append((time.monotonic(),time.time(),rssi))
            self.names[nid] = adv.local_name or device.name or self.names.get(nid,"BLE")

    def snapshot(self):
        now = time.monotonic()
        epoch = time.time()
        result = {}
        with self.lock:
            for address,nid in self.addresses.items():
                buf=self.samples[nid]
                while buf and now-buf[0][0]>MAX_AGE:
                    buf.popleft()
                recent=list(buf)
                result[nid]={"node":nid,"mac":address,"cihaz_adi":self.names.get(nid,"BLE"),
                    "durum":"AKTIF" if recent and not self.error else "ERISILEMEDI",
                    "zaman":epoch, "rssi":round(statistics.median(s[2] for s in recent),1) if recent and not self.error else None,
                    "rssi_zaman":recent[-1][1] if recent else None,
                    "age":max(0,now-recent[-1][0]) if recent else None}
            return {"demo":self.demo,"nodes":result,"error":self.error}

    async def scan(self):
        from bleak import BleakScanner
        async with BleakScanner(detection_callback=self.receive):
            print("Canli BLE taramasi basladi. GATT baglantisi kurulmaz.", flush=True)
            while True:
                await asyncio.sleep(1)

    def run(self):
        try:
            asyncio.run(self.scan())
        except Exception as exc:
            with self.lock:
                self.error=f"{type(exc).__name__}: {exc}"
            print("Bluetooth hatasi:",self.error,flush=True)

class Handler(SimpleHTTPRequestHandler):
    def send_data(self, data, content_type):
        self.send_response(200)
        self.send_header("Content-Type",content_type)
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path=urlsplit(self.path).path
        if path in ("/api/pc-konum","/api/bluetooth"):
            snap=self.server.tracker.snapshot()
            self.send_data(json.dumps(snap if path.endswith("pc-konum") else snap["nodes"],allow_nan=False).encode(),"application/json; charset=utf-8")
        elif path in ("/"+HTML,"/index.html") and (ROOT/path.lstrip("/")).is_file():
            try:
                # Sunucu diskteki asil, kalici HTML'yi sunar. Gecici ekleme yok.
                self.send_data((ROOT/path.lstrip("/")).read_bytes(),"text/html; charset=utf-8")
            except OSError as exc:
                self.send_error(500,str(exc).encode("ascii","replace").decode())
        else:
            super().do_GET()

    def log_message(self,fmt,*args):
        if "200" not in args:
            super().log_message(fmt,*args)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo",action="store_true",help="Bluetooth olmadan sabit kisi konumu testi")
    parser.add_argument("--entegre",action="store_true",help="Yalnizca HTML dosyalarini guncelle ve cik")
    args=parser.parse_args()
    try:
        integrate_project(ROOT)
        if args.entegre:
            print("Bitti. HTML dosyasini dogrudan acabilir veya Git'e ekleyebilirsiniz.",flush=True)
            return
        from bluetooth_config import NODES
        addresses={nid:NODES[nid] for nid in IDS}
        if len(set(address.upper() for address in addresses.values()))!=7:
            raise ValueError("Z1-Z7 MAC adresleri farkli olmali")
        tracker=Tracker(addresses,args.demo)
        server=ThreadingHTTPServer(("127.0.0.1",8765),partial(Handler,directory=str(ROOT)))
        server.tracker=tracker
    except Exception as exc:
        raise SystemExit(f"Baslatilamadi: {exc}\nEski sunucuyu Ctrl+C ile durdurun. Dosyalari proje klasorunde kontrol edin.")
    if not args.demo:
        threading.Thread(target=tracker.run,daemon=True).start()
    print("DEMO - sabit kisi konumu" if args.demo else "CANLI - BLE reklam taramasi",flush=True)
    print("http://127.0.0.1:8765/"+HTML,flush=True)
    print("Durdurmak icin Ctrl+C.",flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nSunucu durdu.")
    finally:
        server.server_close()

if __name__=="__main__":
    main()
