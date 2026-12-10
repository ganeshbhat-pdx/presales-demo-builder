"""Check the embedded For PDX briefing in a real (headless) browser.

Usage (from the project folder):
    python _tools/briefing/check_briefing.py               launcher, playback, captions, Esc, shot=1
    python _tools/briefing/check_briefing.py --shot c03    also save a picture of chapter c03 in the player

Works on a temporary copy of the prototype with a small test script added, so the
deliverable itself is never touched. Checks: the launcher shows bottom-left, it
opens the player, the clock and the word-by-word captions advance, every chapter's
picture fits the stage with every item showing by the chapter's end, every number
shows its source, every deep link is a real scene in window.DEMO, every button has
a name, Esc closes, and the launcher is gone under shot=1 and in screenshot mode. At
every size: the cover's call to action never sits on the title's heading or line, and
no word in a picture breaks across two lines or spills out of its box. It also warns
when a roles picture names a role or persona the prototype's window.DEMO.roles does not
have, and reports the smallest text in any picture and how full the pictures are.
It also fails when the briefing runs under 12 minutes or a part of
04_Demo/presenter-script.json has no chapter, when a number is wider than its card, when the
big chapter number behind a picture sits under an item or button, when a screen pin's badge
covers the element it lights or leaves the picture, when the camera lets go of a pin the
last sentence names, when the chapter list loses the current chapter after a paused seek, when
the launcher sits on the opening page's words or controls, when a handset's close up cuts the
element it lights, and when a short last row of cards, terms or numbers is not centred.
Pictures go to 04_Demo/briefing/qa/. Exit code 0 only when everything passes.
"""
from __future__ import annotations

import argparse
import html as htmllib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # the _tools folder
from common import dcstate, browser  # noqa: E402
from briefing import brieflib as bl  # noqa: E402
from briefing.embed_briefing import find_prototype  # noqa: E402

PROBE_HEAD = """<script>window.__dcbErrors=[];addEventListener("error",function(e){__dcbErrors.push(String(e.message||e))});
addEventListener("unhandledrejection",function(e){__dcbErrors.push("promise: "+String(e.reason))});</script>
<style>.dcb-player *,.dcb-player *::before,.dcb-player *::after{transition:none!important;animation:none!important}</style>"""

PROBE = r"""<script>
(function(){
  var R={};
  function fin(){ R.errors=(window.__dcbErrors||[]).slice(0,5); R.viewport=[innerWidth,innerHeight];
    document.documentElement.setAttribute("data-dcb-check",JSON.stringify(R));
    try{ var m=/[?&]dcbsize=(\d+x\d+)/.exec(location.search); if(m&&parent!==window) parent.postMessage({dcbCheck:R,size:m[1]},"*"); }catch(e){} }
  function later(ms,fn){ setTimeout(function(){ try{ fn(); }catch(e){ R.error=String(e&&e.stack||e); fin(); } },ms); }
  function shown(e){ var r=e.getBoundingClientRect(); return r.width>0&&r.height>0&&getComputedStyle(e).visibility!=="hidden"&&+getComputedStyle(e).opacity>0; }
  function hit(a,b){ return a.left<b.right-1&&b.left<a.right-1&&a.top<b.bottom-1&&b.top<a.bottom-1; }
  /* every word of a picture: on one line, and inside its own box (hyphens may break) */
  function badWords(root){
    var out=[], r=document.createRange(), walk=document.createTreeWalker(root,NodeFilter.SHOW_TEXT,{acceptNode:function(t){
      return t.nodeValue.trim()&&t.parentElement&&!t.parentElement.closest(".dcb-shotimg,.dcb-wm,.dcb-artbox,.dcb-chrome,code,.dcb-sr,[hidden]")?1:2; }}), t;
    while((t=walk.nextNode())&&out.length<4){
      if(/^(nowrap|pre)/.test(getComputedStyle(t.parentElement).whiteSpace)) continue;
      var b=t.parentElement; while(b&&b!==root&&getComputedStyle(b).display.indexOf("inline")===0) b=b.parentElement;
      var cs=getComputedStyle(b), bb=b.getBoundingClientRect(); if(!bb.width) continue;
      var l=bb.left+parseFloat(cs.paddingLeft)+parseFloat(cs.borderLeftWidth), rt=bb.right-parseFloat(cs.paddingRight)-parseFloat(cs.borderRightWidth);
      var rx=/[^\s\-\u2010]+[\-\u2010]?/g, m;
      while((m=rx.exec(t.nodeValue))){ r.setStart(t,m.index); r.setEnd(t,m.index+m[0].replace(/[\-\u2010]$/,"").length);
        var rs=r.getClientRects(); if(!rs.length||!rs[0].width) continue;
        if(rs.length>1) { out.push(m[0]+" (on two lines)"); break; }
        if(rs[0].right>rt+1.5||rs[0].left<l-1.5){ out.push(m[0]+" (wider than its box)"); break; } } }
    return out; }
  /* rows of things (words of a line, chips of a row): their tops, merged within 3 px */
  function rowsOf(list){ var tops=[]; list.forEach(function(e){ var t=Math.round(e.getBoundingClientRect().top); if(!tops.some(function(x){ return Math.abs(x-t)<3; })) tops.push(t); }); return tops; }
  /* how many words sit on a block's last line (a Range per word) */
  function lastLineWords(el){ var tn=[], w=document.createTreeWalker(el,NodeFilter.SHOW_TEXT), t, words=[], r=document.createRange();
    while((t=w.nextNode())){ var rx=/\S+/g, m; while((m=rx.exec(t.nodeValue))){ r.setStart(t,m.index); r.setEnd(t,m.index+m[0].length); var q=r.getClientRects(); if(q.length) words.push(Math.round(q[q.length-1].top)); } }
    if(words.length<2) return [0,0]; var last=Math.max.apply(null,words), lines=rowsOf([]).length; var tops=[]; words.forEach(function(v){ if(!tops.some(function(x){ return Math.abs(x-v)<3; })) tops.push(v); });
    return [tops.length, words.filter(function(v){ return Math.abs(v-last)<3; }).length]; }
  /* the people an "As ..." chip names, against the roles in the chapter's steps */
  function chipRoles(sc){ var chip=sc.querySelector(".dcb-as"); if(!chip) return null;
    var segs=[].map.call(chip.querySelectorAll(".dcb-asp"),function(g){ return {role:g.getAttribute("data-role")||"", text:g.textContent}; });
    var steps=[].map.call(sc.querySelectorAll(".dcb-step[data-role]"),function(x){ return x.getAttribute("data-role"); }).filter(Boolean);
    return {segs:segs, steps:steps}; }
  /* the smallest text a viewer can read in the picture (decorative and hidden parts aside) */
  function smallest(root){
    var min=99, at="";
    [].forEach.call(root.querySelectorAll("*"),function(e){
      if(e.closest("[aria-hidden='true'],.dcb-sr,[hidden]")) return;
      var own=[].some.call(e.childNodes,function(n){ return n.nodeType===3&&n.nodeValue.trim(); }); if(!own||!shown(e)) return;
      var f=parseFloat(getComputedStyle(e).fontSize); if(f<min){ min=f; at=(e.className&&e.className.baseVal===undefined?e.className:e.tagName.toLowerCase())||e.tagName.toLowerCase(); } });
    return [min,at]; }
  addEventListener("load",function(){ later(1400,function(){
    var B=window.DCBrief; R.present=!!(B&&B.present);
    if(!R.present){ fin(); return; }
    var L=document.getElementById("dcb-launcher"), r=L&&L.getBoundingClientRect();
    R.launcher=!!(r&&r.width>0&&r.height>0);
    R.launcherBox=r?[Math.round(r.left),Math.round(r.top),Math.round(r.width),Math.round(r.height),innerWidth,innerHeight]:null;
    R.launcherClear=!!(B.launcherClear&&B.launcherClear()); R.launcherMode=B.launcherMode?B.launcherMode():"";
    R.launcherFont=L?parseFloat(getComputedStyle(L).fontSize):0;
    L.click();
    R.opened=!!document.querySelector(".dcb-player");
    later(900,function(){
    /* the cover: its call to action never on the title's heading or line */
    var cov=[].filter.call(document.querySelectorAll(".dcb-cover-in"),shown), tt=[].filter.call(document.querySelectorAll(".dcb-title h2,.dcb-title p"),shown);
    R.coverShown=cov.length>0; R.coverHits=[];
    cov.forEach(function(c){ tt.forEach(function(t){ if(hit(c.getBoundingClientRect(),t.getBoundingClientRect())) R.coverHits.push(t.tagName.toLowerCase()); }); });
    /* role truth: every role and persona on a roles picture is one of the prototype's people */
    R.roleWarn=[];
    try{ var data=JSON.parse(document.getElementById("dc-briefing-data").textContent), people=(window.DEMO&&window.DEMO.roles)||[];
      if(people.length) (data.chapters||[]).forEach(function(c){ var v=c.visual; if(!v||v.kind!=="roles"||!v.data) return;
        (v.data.roles||[]).forEach(function(r){ var p=people.filter(function(x){ return (r.id&&x.id===r.id)||String(x.name).toLowerCase()===String(r.name||"").toLowerCase(); })[0];
          if(!p) R.roleWarn.push(c.id+": "+r.name+" is not one of the prototype's roles");
          else { if(p.name!==r.name) R.roleWarn.push(c.id+": "+r.name+" is called "+p.name+" in the prototype");
            if(r.persona&&p.persona&&p.persona!==r.persona) R.roleWarn.push(c.id+": "+r.name+" is played by "+p.persona+", not "+r.persona); } }); }); }
    catch(e){ R.roleWarn.push("could not read the briefing data: "+e); }
    R.hscroll=[];
    [".dcb-player",".dcb-top",".dcb-main",".dcb-ctl",".dcb-cc",".dcb-side",".dcb-help"].forEach(function(s){ var e=document.querySelector(s);
      if(e&&e.offsetParent!==null&&e.scrollWidth>e.clientWidth+1) R.hscroll.push(s.slice(5)); });
    if(document.documentElement.scrollWidth>innerWidth+1) R.hscroll.push("page");
    var s0=B.state(); R.sentences=s0.sentences; R.clips=s0.clips; R.total=s0.total;
    R.unnamed=[].filter.call(document.querySelectorAll(".dcb-player button"),function(b){ return !((b.getAttribute("aria-label")||"").trim()||b.textContent.trim()); }).length;
    /* a name read from glued words ("chaptersFrom") is no name */
    R.glued=[].filter.call(document.querySelectorAll(".dcb-player button"),function(b){ return !(b.getAttribute("aria-label")||"").trim()&&/[a-z][A-Z]/.test(b.textContent.replace(/\s+/g," ")); }).map(function(b){ return b.textContent.trim().slice(0,40); });
    var known=((window.DEMO&&window.DEMO.scenes)||[]).map(function(s){ return s.hash; }).concat(["#/","#/welcome"]);
    R.badLinks=(B.links?B.links():[]).filter(function(h){ return known.indexOf(h)<0; }).slice(0,5);
    B.play();
    later(1500,function(){
      var s1=B.state(); R.t1=s1.t; R.word1=s1.word; R.line1=s1.line;
      later(2500,function(){
        var s2=B.state(); R.t2=s2.t; R.word2=s2.word; R.line2=s2.line; R.playing=s2.playing;
        R.captionWords=document.querySelectorAll(".dcb-cc span").length;
        var cur=document.querySelector(".dcb-cc span.dcb-cur"); R.currentWord=cur?cur.textContent:null;
        B.pause(); R.overflow=[]; R.minFont=99; R.minAt=""; R.hiddenAtEnd=[]; R.unsourced=[]; R.words=[]; R.fill=[]; R.wmHits=[]; R.badge=[]; R.camHold=[]; var ch=B.chapters();
        R.idSplit=[]; R.kpiRows=[]; R.lone=[]; R.headOrphan=[]; R.chip=[]; R.capOrphan=[]; R.capMulti=0; R.litOut=[]; R.badgeText=[]; R.lensOut=[]; R.lensUsed=0; R.shortRow=[];
        var people=(window.DEMO&&window.DEMO.roles)||[];
        for(var i=0;i<ch.length;i++){ B.seek(ch[i].end-0.2); var sc=document.querySelector(".dcb-scene"), bd=sc&&sc.querySelector(".dcb-body");
          if(!sc||sc.scrollHeight>sc.clientHeight+2||(bd&&bd.scrollHeight>bd.clientHeight+2)) R.overflow.push(ch[i].id);
          if(sc){ var sm=smallest(sc); if(sm[0]<R.minFont){ R.minFont=sm[0]; R.minAt=ch[i].id+" "+sm[1]; }
            var bw=badWords(sc); if(bw.length) R.words.push(ch[i].id+": "+bw.join(", "));
            var md=sc.querySelector(".dcb-mid"), nt=sc.querySelector(".dcb-note");
            if(md&&bd){ var fl=Math.round(100*md.offsetHeight/Math.max(1,bd.clientHeight-(nt?nt.offsetHeight+(parseFloat(getComputedStyle(bd).rowGap)||0):0)));
              R.fill.push(fl); (R.fillBy=R.fillBy||[]).push(ch[i].id+" "+fl+"% "+sm[0].toFixed(1)+"px "+String(sm[1]).split(" ")[0]); } }
          if(sc&&sc.querySelector("[data-s]:not(.dcb-on)")) R.hiddenAtEnd.push(ch[i].id);
          if(sc){ /* a number wider than its card */
            [].forEach.call(sc.querySelectorAll(".dcb-kv"),function(k){ if(k.scrollWidth>k.clientWidth+1) R.words.push(ch[i].id+": "+k.textContent.replace(/\s+/g," ").trim()+" (number wider than its card by "+(k.scrollWidth-k.clientWidth)+" px)"); });
            /* the chapter number behind the picture never under an item or a button */
            var wm=sc.querySelector(".dcb-wm");
            if(wm&&getComputedStyle(wm).display!=="none"&&getComputedStyle(wm).visibility!=="hidden"){ var wr=wm.getBoundingClientRect();
              if([].some.call(sc.querySelectorAll(".dcb-it,button,.dcb-note,.dcb-shot"),function(e){ if(e.closest(".dcb-shotimg")) return false; var b=e.getBoundingClientRect(); return b.width>0&&b.height>0&&hit(wr,b); })) R.wmHits.push(ch[i].id); } }
          if(sc&&[].some.call(sc.querySelectorAll(".dcb-kpi"),function(k){ var s=k.querySelector(".dcb-src"); return !s||!s.textContent.trim(); })) R.unsourced.push(ch[i].id);
          if(sc){ /* a record id never breaks at its hyphen */
            var tw=document.createTreeWalker(sc,NodeFilter.SHOW_TEXT), tn, rg=document.createRange();
            while((tn=tw.nextNode())){ if(!tn.parentElement||tn.parentElement.closest(".dcb-shotimg,.dcb-sr,[hidden]")) continue; var rx=/[A-Z]{1,4}-\d{2,}/g, mm;
              while((mm=rx.exec(tn.nodeValue))){ rg.setStart(tn,mm.index); rg.setEnd(tn,mm.index+mm[0].length); var qs=[].filter.call(rg.getClientRects(),function(q){ return q.width>0; });
                if(qs.length>1&&Math.abs(qs[0].top-qs[qs.length-1].top)>2) R.idSplit.push(ch[i].id+" "+mm[0]); } }
            /* the numbers in one row of number cards start level */
            var rows={}; [].forEach.call(sc.querySelectorAll(".dcb-kpi"),function(k){ var t=Math.round(k.getBoundingClientRect().top), v=k.querySelector(".dcb-kv b"); if(!v) return;
              var key=Object.keys(rows).filter(function(x){ return Math.abs(+x-t)<3; })[0]||t; (rows[key]=rows[key]||[]).push(v.getBoundingClientRect().top); });
            Object.keys(rows).forEach(function(k){ var v=rows[k]; if(v.length>1&&Math.max.apply(null,v)-Math.min.apply(null,v)>2) R.kpiRows.push(ch[i].id+" ("+Math.round(Math.max.apply(null,v)-Math.min.apply(null,v))+" px)"); });
            /* a short last row of cards, terms or numbers sits centred under the rows above it */
            [].forEach.call(sc.querySelectorAll(".dcb-cards,.dcb-terms,.dcb-kpis"),function(g){ var k=[].filter.call(g.children,function(x){ return x.offsetParent!==null; }); if(k.length<3) return;
              var tops=rowsOf(k); if(tops.length<2) return; var lt=Math.max.apply(null,tops), last=k.filter(function(x){ return Math.abs(Math.round(x.getBoundingClientRect().top)-lt)<3; }),
                first=k.filter(function(x){ return Math.abs(Math.round(x.getBoundingClientRect().top)-Math.min.apply(null,tops))<3; });
              if(last.length>=first.length) return; var gr=g.getBoundingClientRect(), l=last[0].getBoundingClientRect().left-gr.left, r=gr.right-last[last.length-1].getBoundingClientRect().right;
              if(Math.abs(l-r)>2) R.shortRow.push(ch[i].id+" ("+last.length+" of "+first.length+", "+Math.round(l)+" px left, "+Math.round(r)+" px right)"); });
            /* a row of chips never leaves one alone on its last row */
            [].forEach.call(sc.querySelectorAll(".dcb-chips,.dcb-can"),function(c){ var k=[].slice.call(c.children); if(k.length<3||!k[0].offsetParent) return; var tops=rowsOf(k);
              if(tops.length>1&&tops.length<k.length&&Math.abs(k[k.length-1].getBoundingClientRect().top-k[k.length-2].getBoundingClientRect().top)>=3) R.lone.push(ch[i].id+" "+k[k.length-1].textContent.trim()); });
            /* a heading never ends on one word alone */
            [].forEach.call(sc.querySelectorAll(".dcb-head h3,.dcb-title h2"),function(h){ var lw=lastLineWords(h); if(lw[0]>1&&lw[1]===1) R.headOrphan.push(ch[i].id+": "+h.textContent.trim()); });
            /* the "As ..." chip names exactly the people the steps are signed in as, each as the prototype has them */
            var cr=chipRoles(sc);
            if(cr){ var have=cr.segs.map(function(g){ return g.role; }), want=cr.steps.filter(function(v,ix,a){ return a.indexOf(v)===ix; });
              if(want.length&&(want.some(function(r){ return have.indexOf(r)<0; })||have.some(function(r){ return want.indexOf(r)<0; }))) R.chip.push(ch[i].id+": the chip says "+have.join(", ")+" but the steps are signed in as "+want.join(", "));
              cr.segs.forEach(function(g){ var pp=people.filter(function(x){ return x.id===g.role; })[0]; if(pp&&pp.persona&&g.text.indexOf(String(pp.persona).split(" ")[0])<0) R.chip.push(ch[i].id+": "+g.role+" is played by "+pp.persona+", not "+g.text.trim()); }); } } }
        /* captions: balanced, never one word alone on the last line, for every sentence */
        for(var li2=0;li2<ch.length;li2++){ for(var lj=0;lj<ch[li2].lines.length;lj++){ var LL=ch[li2].lines[lj]; B.seek(LL.start+0.3);
          var cc=document.querySelector(".dcb-cc"), sp=[].filter.call(cc.querySelectorAll("span"),function(x){ return x.textContent.trim(); });
          if(sp.length>1){ var tps=rowsOf(sp); if(tps.length>1){ R.capMulti++; var lt=Math.max.apply(null,tps);
            if(sp.filter(function(x){ return Math.abs(Math.round(x.getBoundingClientRect().top)-lt)<3; }).length===1) R.capOrphan.push(LL.key+" '"+sp[sp.length-1].textContent+"'"); } } } }
        R.chapters=ch.length;
        /* screens: on every sentence that names a pin, its badge sits clear of the lit ring and
           inside the picture; a pin named by the last sentence keeps the camera on it. Each
           sentence waits for its pictures to decode, as a viewer's would. */
        var jobs=[]; for(var c=0;c<ch.length;c++){ if(ch[c].kind!=="screen"&&ch[c].kind!=="steps") continue; for(var j=0;j<ch[c].lines.length;j++) jobs.push([c,j]); }
        function pins(k){ if(k>=jobs.length){ tail(); return; }
          var c=jobs[k][0], j=jobs[k][1], Lj=ch[c].lines[j], t=Lj.start+Lj.speak*0.6, tries=0; B.seek(t);
          (function ready(){ var s2=document.querySelector(".dcb-scene"), ims=s2?[].slice.call(s2.querySelectorAll("img")):[];
            if(ims.some(function(im){ return !im.complete||!im.naturalWidth; })&&++tries<40){ setTimeout(ready,25); return; }
            B.seek(t);
            var kb=s2&&(s2.querySelector(".dcb-kb.dcb-campic.dcb-act")||s2.querySelector(".dcb-kb.dcb-campic:not(.dcb-layer)")), lit=kb?kb.querySelectorAll(".dcb-pin.dcb-now"):[];
            if(kb&&lit.length){
              var sp=kb.querySelector(".dcb-spot"), box=s2.querySelector(".dcb-shotimg").getBoundingClientRect(), spr=sp&&kb.classList.contains("dcb-cam")?sp.getBoundingClientRect():null;
              if(spr&&(spr.left<box.left-1.5||spr.right>box.right+1.5||spr.top<box.top-1.5||spr.bottom>box.bottom+1.5)) R.litOut.push(ch[c].id+" sentence "+j);
              var kr=kb.getBoundingClientRect();
              [].forEach.call(lit,function(p){ var bg=p.firstElementChild&&p.firstElementChild.getBoundingClientRect(); if(!bg||!bg.width||getComputedStyle(p.firstElementChild).visibility==="hidden") return;
                String(p.getAttribute("data-near")||"").split(";").forEach(function(t){ var v=t.split(",").map(Number); if(v.length!==4||v.some(isNaN)) return;
                  var q={left:kr.left+v[0]/100*kr.width, top:kr.top+v[1]/100*kr.height}; q.right=q.left+v[2]/100*kr.width; q.bottom=q.top+v[3]/100*kr.height;
                  var ox=Math.min(bg.right,q.right)-Math.max(bg.left,q.left), oy=Math.min(bg.bottom,q.bottom)-Math.max(bg.top,q.top);
                  if(ox>2&&oy>2&&!(spr&&q.left>=spr.left-1&&q.right<=spr.right+1&&q.top>=spr.top-1&&q.bottom<=spr.bottom+1)) R.badgeText.push(ch[c].id+" sentence "+j); });
                if(spr&&p.classList.contains("dcb-boxpin")&&hit(bg,spr)) R.badge.push(ch[c].id+" sentence "+j+": badge on the lit element");
                if(bg.left<box.left-2||bg.right>box.right+2||bg.top<box.top-2||bg.bottom>box.bottom+2) R.badge.push(ch[c].id+" sentence "+j+": badge cut off by the frame"); });
              /* a handset's close up shows the lit element whole inside its window */
              var lw=s2.querySelector(".dcb-lensed .dcb-lens-win"), rg2=lw&&s2.querySelector(".dcb-lensed .dcb-lens.dcb-lit .dcb-lens-ring");
              if(lw){ R.lensUsed++; var wr2=lw.getBoundingClientRect(), rr2=rg2&&rg2.getBoundingClientRect();
                if(!rr2||rr2.left<wr2.left-1.5||rr2.right>wr2.right+1.5||rr2.top<wr2.top-1.5||rr2.bottom>wr2.bottom+1.5) R.lensOut.push(ch[c].id+" sentence "+j); }
              if(j===ch[c].lines.length-1){ var m=/scale\(([\d.]+)\)/.exec(kb.style.transform||""), sc3=m?+m[1]:1, b4=String(lit[0].getAttribute("data-box")||"").split(",").map(Number);
                if(b4.length===4&&Math.max(b4[2]-b4[0],b4[3]-b4[1])<60&&sc3<1.02) R.camHold.push(ch[c].id); } }
            setTimeout(function(){ try{ pins(k+1); }catch(e){ R.error=String(e&&e.stack||e); fin(); } },0); })(); }
        function tail(){
        /* the chapter list follows a paused seek: the current chapter's row is in view */
        R.listFollows=null; R.listFits=null; R.clockMoves=null;
        var tmEl=document.querySelector(".dcb-time");
        if(tmEl&&R.total>600){ B.seek(9); var w1=tmEl.getBoundingClientRect().width; B.seek(605); R.clockMoves=Math.abs(tmEl.getBoundingClientRect().width-w1)>0.5; }
        var lst=document.querySelector(".dcb-list");
        if(lst&&lst.offsetParent!==null&&lst.clientHeight>0){ B.seek(ch[ch.length-2].start+0.5);
          var row=document.querySelector(".dcb-ch.dcb-cur"), lr=lst.getBoundingClientRect(), rr=row&&row.getBoundingClientRect();
          R.listFollows=!!(rr&&rr.top>=lr.top-1&&rr.bottom<=lr.bottom+1); R.listFits=lst.scrollHeight<=lst.clientHeight+1; }
        document.dispatchEvent(new KeyboardEvent("keydown",{key:"Escape",bubbles:true}));
        R.escCloses=!document.querySelector(".dcb-player");
        document.documentElement.classList.add("dc-shot");
        later(300,function(){
          var L2=document.getElementById("dcb-launcher"); R.classHides=!L2||getComputedStyle(L2).display==="none";
          document.documentElement.classList.remove("dc-shot");
          var h=location.hash||"#/"; location.hash=h+(h.indexOf("?")>=0?"&":"?")+"shot=1";
          later(500,function(){ R.shotHides=!document.getElementById("dcb-launcher"); fin(); });
        });
        }
        pins(0);
      });
    });
    });
  }); });
})();
</script>"""

SHOT = r"""<script>
addEventListener("load",function(){ setTimeout(function(){
  var B=window.DCBrief; if(!B||!B.present) return;
  var ch=B.chapters(), i=Math.max(0,ch.findIndex(function(c){return c.id===%s;}));
  var L=ch[i].lines[%s?0:ch[i].lines.length-1];
  B.open(); B.seek(L.start+L.speak*0.55);
},300); });
</script>"""


def inject(page: str, extra: str) -> str:
    m = re.search(r"<head\b[^>]*>", page, re.I)
    page = page[:m.end()] + PROBE_HEAD + page[m.end():] if m else PROBE_HEAD + page
    i = page.lower().rfind("</body>")
    return page[:i] + extra + page[i:] if i >= 0 else page + extra


def dump_dom(page: Path, width: int = 1440, height: int = 900, budget_ms: int = 20000) -> str:
    exe = browser.find_browser()
    if not exe:
        raise SystemExit("No Chrome or Edge found for the check. Install Google Chrome or set DC_BROWSER.")
    with tempfile.TemporaryDirectory(prefix="dc-brief-") as profile:
        r = subprocess.run([exe, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                            "--allow-file-access-from-files", "--autoplay-policy=no-user-gesture-required", "--mute-audio",
                            f"--user-data-dir={profile}", f"--window-size={width},{height}", f"--virtual-time-budget={budget_ms}",
                            "--dump-dom", browser.file_url(page)], capture_output=True, text=True, encoding="utf-8", timeout=120)
    return r.stdout


SIZES = "1440x900,1366x768,1920x1080,2560x1440,1024x768,768x1024,375x812"


# Headless windows are never narrower than about 500 px and lose some height to the
# window frame, so each size runs in an iframe of exactly that size: an iframe's
# viewport is its own box, and the player's media queries see that width.
FRAMES = """<!doctype html><html><head><meta charset="utf-8"></head><body style="margin:0">
<script>
var sizes=%s, got={};
addEventListener("message",function(e){ if(e.data&&e.data.dcbCheck){ got[e.data.size]=e.data.dcbCheck;
  document.documentElement.setAttribute("data-dcb-all",JSON.stringify(got)); } });
sizes.forEach(function(s){ var f=document.createElement("iframe"); f.width=s[0]; f.height=s[1];
  f.style.cssText="border:0;display:block"; f.src="check.html?dcbsize="+s[0]+"x"+s[1]+"#/"; document.body.appendChild(f); });
</script></body></html>"""


def run_probes(tmp: Path, page: str, sizes: list[tuple[int, int]]) -> dict:
    (tmp / "check.html").write_text(inject(page, PROBE), encoding="utf-8", newline="")
    frames = tmp / "frames.html"
    frames.write_text(FRAMES % json.dumps([list(s) for s in sizes]), encoding="utf-8", newline="")
    m = re.search(r'data-dcb-all="([^"]*)"', dump_dom(frames, 1440, 900, budget_ms=60000))
    got = json.loads(htmllib.unescape(m.group(1))) if m else {}
    return {(w, h): got.get(f"{w}x{h}") for w, h in sizes}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Check the embedded For PDX briefing in a headless browser.")
    ap.add_argument("--project")
    ap.add_argument("--prototype")
    ap.add_argument("--sizes", default=SIZES, help=f"window sizes to check the fit at (default {SIZES})")
    ap.add_argument("--shot", metavar="CHAPTER_ID", help="also save 04_Demo/briefing/qa/player-<id>.png")
    ap.add_argument("--at-start", action="store_true", help="with --shot: picture the chapter's first sentence instead of its last")
    ap.add_argument("--detail", action="store_true", help="also list, per size, each picture's fullness and smallest text")
    args = ap.parse_args()
    root = Path(args.project).resolve() if args.project else dcstate.require_root()
    data = dcstate.normalise(dcstate.load(root))
    proto = find_prototype(root, data, args.prototype)
    if not proto.is_file():
        print(f"The prototype file was not found: {proto}")
        return 1
    sizes = []
    for part in args.sizes.split(","):
        w, _x, h = part.strip().lower().partition("x")
        if not (w.isdigit() and h.isdigit()):
            print(f"Sizes look like 1440x900, not '{part}'.")
            return 1
        sizes.append((int(w), int(h)))
    page = proto.read_text(encoding="utf-8")
    qa = bl.briefing_dir(root) / "qa"
    tmp = Path(tempfile.mkdtemp(prefix="dc-brief-check-"))
    results = {}
    try:
        results = run_probes(tmp, page, sizes)
        if args.shot:
            shot_page = tmp / "shot.html"
            first = "true" if args.at_start else "false"   # mid-way through the first or the last sentence
            shot_page.write_text(inject(page, SHOT % (json.dumps(args.shot), first)), encoding="utf-8", newline="")
            out = qa / f"player-{args.shot}.png"
            browser.screenshot(browser.file_url(shot_page), out, width=1440, height=900, scale=1, budget_ms=6000)
            print(f"Saved a picture of chapter {args.shot} in the player: {out.relative_to(root).as_posix()}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    R = results[sizes[0]]
    if not R:
        print("The check did not finish: the page never reported back (is the briefing embedded?).")
        return 1
    checks = [
        ("briefing data present", R.get("present")),
        ("launcher shows bottom-left", R.get("launcher") and R["launcherBox"][0] < 40 and R["launcherBox"][1] > R["launcherBox"][5] - 300),
        ("launcher text is 12 px or more", (R.get("launcherFont") or 0) >= 12),
        ("opens the player", R.get("opened")),
        # a recorded voice may take a moment to start (the clock waits up to 1.2 s for it), so the clock
        # must move between the two readings, not necessarily before the first
        ("clock runs", (R.get("t2") or 0) > (R.get("t1") or 0) and (R.get("t2") or 0) > 0.5),
        ("captions advance word by word", (R.get("line2"), R.get("word2")) != (R.get("line1"), R.get("word1")) and (R.get("captionWords") or 0) > 0),
        ("every item shows by its chapter's end", R.get("hiddenAtEnd") == []),
        ("every number shows its source", R.get("unsourced") == []),
        ("every deep link is a real scene", R.get("badLinks") == []),
        ("every button has a name", R.get("unnamed") == 0),
        ("no button's name is two words run together", R.get("glued") == []),
        ("the clock keeps its width past 10:00, so nothing beside it moves", R.get("clockMoves") is not True),
        ("Esc closes", R.get("escCloses")),
        ("hidden under shot=1", R.get("shotHides")),
        ("hidden in screenshot mode (html.dc-shot)", R.get("classHides")),
        ("no script errors", not R.get("error") and not R.get("errors")),
    ]
    for (w, h), r in results.items():
        ok = bool(r) and r.get("overflow") == [] and not r.get("hscroll") and r.get("opened") and r.get("viewport") == [w, h]
        fill = r.get("fill") or [] if r else []
        checks.append((f"fits at {w}x{h} (smallest picture text {r.get('minFont', 0):.1f}px"
                       + (f", body {min(fill)} to {max(fill)} per cent full" if fill else "") + ")" if r
                       else f"fits at {w}x{h} (did not report back)", ok))
    checks.append(("the cover never sits on the title, at every size",
                   all(r and r.get("coverShown") and r.get("coverHits") == [] for r in results.values())))
    checks.append(("no word or number in a picture breaks or spills, at every size",
                   all(r and r.get("words") == [] for r in results.values())))
    checks.append(("the chapter number behind a picture never sits under an item or a button, at every size",
                   all(r and r.get("wmHits") == [] for r in results.values())))
    checks.append(("every pin badge sits clear of its lit element and inside the picture, at every size",
                   all(r and r.get("badge") == [] for r in results.values())))
    checks.append(("the camera holds on a pin the last sentence names", R.get("camHold") == []))
    checks.append(("the lit element stays whole inside the frame (a handset's too), at every size",
                   all(r and r.get("litOut") == [] for r in results.values())))
    checks.append(("a handset's close up shows the lit element whole, at every size it has room",
                   all(r and r.get("lensOut") == [] for r in results.values())))
    checks.append(("a short last row of cards sits centred under the rows above it, at every size",
                   all(r and r.get("shortRow") == [] for r in results.values())))
    checks.append(("no pin badge covers the words around its element, at every size",
                   all(r and r.get("badgeText") == [] for r in results.values())))
    checks.append(("no caption leaves one word alone on its last line, at every size",
                   all(r and r.get("capOrphan") == [] for r in results.values())))
    checks.append(("no heading leaves one word alone on its last line, at every size",
                   all(r and r.get("headOrphan") == [] for r in results.values())))
    checks.append(("no record id (HF-24123) breaks at its hyphen, at every size",
                   all(r and r.get("idSplit") == [] for r in results.values())))
    checks.append(("the numbers in a row of number cards start level (2 px or less), at every size",
                   all(r and r.get("kpiRows") == [] for r in results.values())))
    checks.append(("no row of chips leaves one chip alone on its last row, at every size",
                   all(r and r.get("lone") == [] for r in results.values())))
    checks.append(("each demo chapter's \"As ...\" chip names the people its steps are signed in as",
                   R.get("chip") == []))
    checks.append(("the chapter list keeps the current chapter in view when paused",
                   all(r.get("listFollows") is not False for r in results.values() if r)))
    checks.append(("the launcher sits on none of the opening page's words or controls (a 28 px badge where the corner is busy), at every size",
                   all(r and r.get("launcherClear") for r in results.values())))
    b = bl.load_briefing(root)
    rd = bl.readiness_detail(b, root)
    fails, ready_notes = ([rd["short"]] if rd["short"] else []) + rd["parts"] + rd["newBuild"], rd["notes"]
    checks.append((f"runs at least {bl.MIN_MINUTES} minutes (about {rd['minutes']:.1f})", not rd["short"]))
    checks.append(("every demo part in the presenter script has a chapter", not rd["parts"]))
    if bl.is_new_build(root):
        checks.append(("a new build: no kept or fixed, and the day chapter matches the brief's steps, hand-offs and waits", not rd["newBuild"]))
    failed = [name for name, ok in checks if not ok]
    warns = [("every role and persona is one of the prototype's people", not R.get("roleWarn"))]
    mins = (R.get("total") or 0) / 60
    print(f"Briefing: {R.get('chapters', 0)} chapters, {R.get('sentences', 0)} sentences, {R.get('clips', 0)} with voice, "
          f"{mins:.1f} minutes at 1x.")
    for name, ok in checks:
        print(f"  {'pass' if ok else 'FAIL'}  {name}")
    for name, ok in warns:
        print(f"  {'pass' if ok else 'warn'}  {name}")
    print(f"  (clock {R.get('t1')} s then {R.get('t2')} s; caption sentence {R.get('line1')} word {R.get('word1')}"
          f" then sentence {R.get('line2')} word {R.get('word2')})")
    for (w, h), r in results.items():
        if r and r.get("coverHits"):
            print(f"  At {w}x{h}, the cover's play button sits on the title's " + ", ".join(sorted(set(r["coverHits"]))))
        if r and r.get("coverShown") is False:
            print(f"  At {w}x{h}, no cover was shown on opening")
        if r and r.get("words"):
            print(f"  At {w}x{h}, words that break or spill: " + "; ".join(r["words"][:4]))
        if r and r.get("minAt") and w in (1440, 768):
            print(f"  At {w}x{h}, the smallest text is in {r['minAt']}")
        if r and r.get("overflow"):
            print(f"  At {w}x{h}, too crowded to fit: " + ", ".join(r["overflow"]))
        if r and r.get("hscroll"):
            print(f"  At {w}x{h}, runs off the side: " + ", ".join(r["hscroll"]))
        if r and r.get("wmHits"):
            print(f"  At {w}x{h}, the chapter number sits under an item in: " + ", ".join(r["wmHits"]))
        if r and r.get("badge"):
            print(f"  At {w}x{h}, pin badges: " + "; ".join(r["badge"][:4]))
        for key, label in (("litOut", "the lit element leaves the frame in"), ("badgeText", "a pin badge covers nearby words in"),
                           ("capOrphan", "captions with one word alone on the last line"), ("headOrphan", "headings with one word alone on the last line"),
                           ("idSplit", "record ids broken at the hyphen"), ("kpiRows", "numbers not level in a row"), ("lone", "a chip alone on its row"),
                           ("lensOut", "the close up cuts its lit element in"), ("shortRow", "a short last row not centred in")):
            if r and r.get(key):
                print(f"  At {w}x{h}, {label}: " + "; ".join(map(str, r[key][:5])) + (f" and {len(r[key]) - 5} more" if len(r[key]) > 5 else ""))
        if r and r.get("lensUsed") and w in (1440, 1920):
            print(f"  At {w}x{h}, a handset's close up framed {r['lensUsed']} lit sentence(s)")
        if r and r.get("listFollows") is False:
            print(f"  At {w}x{h}, the current chapter's row is out of view in the chapter list")
        if r and r.get("listFits") is False and (w, h) == (1440, 900):
            print(f"  At {w}x{h}, the chapter list scrolls (not every row fits)")
        if r and not r.get("launcherClear"):
            print(f"  At {w}x{h}, the launcher ({r.get('launcherMode')}) covers the opening page's content")
        elif r and r.get("launcherMode", "pill") != "pill":
            print(f"  At {w}x{h}, the launcher is {'an' if str(r.get('launcherMode')).startswith('edge') else 'a'} {r.get('launcherMode')} (the corner of the opening page is busy)")
    if args.detail:
        for (w, h), r in results.items():
            if r and r.get("fillBy"):
                print(f"  {w}x{h}: " + ", ".join(r["fillBy"]))
    for f in fails:
        print("  " + f[0].upper() + f[1:])
    for n in ready_notes:
        print("  Note: " + n)
    if R.get("camHold"):
        print("  The camera pulls back on a pinned last sentence in: " + ", ".join(R["camHold"]))
    for key, label in (("hiddenAtEnd", "Never shown (check each item's 'at')"), ("unsourced", "Numbers without a source"),
                       ("badLinks", "Deep links that are not scenes"), ("roleWarn", "Roles that do not match the prototype"),
                       ("chip", "Signed-in chips that do not match their steps"), ("glued", "Buttons whose name runs two words together")):
        if R.get(key):
            print(f"  {label}: " + ", ".join(map(str, R[key])))
    if R.get("error") or R.get("errors"):
        print("  Errors: " + "; ".join(([R["error"]] if R.get("error") else []) + R.get("errors", [])))
    dcstate.log(root, "check_briefing: " + ("all passed" if not failed else "failed: " + ", ".join(failed)))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
