(() => {
  "use strict";
  const FEED_URL = "data/results.json";
  const STORAGE_KEY = "grh_seen_official_updates_v4";
  const MAX_SEEN = 500;
  const POLL_MS = 20000;
  let lastHash = "";
  const $ = (s) => document.querySelector(s);
  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const safeUrl = (value) => {
    try { const u = new URL(value, location.href); return u.protocol === "https:" ? u.href : null; }
    catch (_) { return null; }
  };
  const categoryName = (value) => ({
    notification:"Notification",result:"Result",admit_card:"Admit card",answer_key:"Answer key",
    merit_list:"Merit list",cutoff:"Cutoff",exam_schedule:"Exam schedule"
  }[value] || "Official update");

  const isPib = item => /pib|press information bureau|press releases|government & pib/i.test([item.id,item.source_id,item.source_name,item.authority,item.exam_category].filter(Boolean).join(" "));
  const isExamPriority = item => !isPib(item) && item.archive !== true && /result|notification|admit_card|answer_key|merit_list|cutoff|exam_schedule/i.test(String(item.category||"")) && !/annual results old|old archive|historical|public notices information bulletin syllabus universities|home \/ annual results old/i.test(String(item.title||""));
  const isObsoleteLiveAlert = item => {
    const title = String(item.title || item.exam || "");
    const years = [...title.matchAll(/\b(20\d{2})\b/g)].map(match => Number(match[1]));
    // Keep historical archive entries in the directory, but do not surface
    // clearly old notices as new live notifications.
    if (years.length && Math.max(...years) <= new Date().getFullYear() - 2) return true;
    const published = Date.parse(item.published || "");
    if (Number.isFinite(published) && Date.now() - published > 90 * 24 * 60 * 60 * 1000) return true;
    return false;
  };
  const priorityScore = item => isExamPriority(item) ? 0 : isPib(item) ? 2 : 1;
  const itemKindLabel = item => isPib(item) ? "GOVERNMENT & PIB" : isExamPriority(item) ? "EXAM ALERT" : "OFFICIAL UPDATE";
  const itemKindClass = item => isPib(item) ? "is-pib" : isExamPriority(item) ? "is-exam" : "is-general";
  const cleanTitle = item => {
    const candidates=[item.title,item.exam,item.exam_name,item.exam_title,item.post_name].map(value=>String(value||"").replace(/\s+/g," ").replace(/\s*[|·•].*$/,"").trim()).filter(Boolean);
    const generic=/^(result details|notification details|admit card details|answer key details|official update|exam update|latest updates?)$/i;
    return candidates.find(value=>!generic.test(value))||"Official exam update";
  };
  const normalizedTitle = item => cleanTitle(item).toLocaleLowerCase().normalize("NFKC").replace(/[^\p{L}\p{N}]+/gu," ").trim();
  const isNoise = item => {
    // Report-only leads are visible in the website feed with an unverified
    // label, but are not promoted to real-time exam-alert popups.
    if(item.reported_only===true)return true;
    const title=normalizedTitle(item);
    const rawTitle=String(item.title||item.exam||"").toLowerCase();
    const earlySourceId=String(item.source_id||"").toLowerCase();
    const earlySourceName=String(item.source_name||item.authority||"").toLowerCase();
    const hosts=[item.url,item.official_url,item.source_url].map(value=>{try{return new URL(value).hostname.toLowerCase()}catch(_){return ""}});
    const thirdParty=hosts.some(host=>host==="resultbharat.com"||host.endsWith(".resultbharat.com")||host==="bharatresultfind.com"||host.endsWith(".bharatresultfind.com")||host==="indiaresults.com"||host.endsWith(".indiaresults.com"));
    const discoverySource=/^(resultbharat|bharatresultfind|indiaresults)-/.test(earlySourceId)||/^(resultbharat|bharatresultfind|indiaresults)/.test(earlySourceName);
    const ntaLabels=["admit card","download confirmation page","advance city intimation","correction window","score card","final answer key","candidate activity"];
    const ntaCluster=rawTitle.length>150&&ntaLabels.filter(label=>rawTitle.includes(label)).length>=3;
    if(thirdParty||discoverySource||ntaCluster)return true;
    const url=String(item.url||item.official_url||item.source_url||"").toLowerCase();
    if (!title || title.length<8 || isObsoleteLiveAlert(item)) return true;
    if(rawTitle.length>150 && (rawTitle.match(/\b(registration|hall ticket|admit card|exam)\b/g)||[]).length>=5)return true;
    const sourceId=String(item.source_id||"").toLowerCase();
    const sourceName=String(item.source_name||item.authority||"").toLowerCase();
    const sourceUrl=String(item.url||item.official_url||"").toLowerCase();
    const sbiBiodata=/^sbi-/.test(sourceId)||/state bank of india|\bsbi\b/.test(sourceName);
    if(sbiBiodata && /\b(?:sco|specialist cadre officer)\b/i.test(rawTitle) && /bio[\W_]*data/i.test(sourceUrl))return true;
    const upscClusterLabels=["applicants' list","notices","corrigendum","scrutiny","interview schedules","results","marks information","recruitment cases","kept on hold"];
    if(rawTitle.length>120 && /\bopen_in_new\b/.test(rawTitle) && upscClusterLabels.filter(label=>rawTitle.includes(label)).length>=5)return true;
    if(rawTitle.length>100 && (rawTitle.match(/\bopen_in_new\b/g)||[]).length>=2)return true;
    // Suppress navigation/menu text scraped as if it were an announcement.
    const menuPatterns = [
      /\bhome current vacancies vacancies call letters results summer placements research internship scholarships post based rosters/,
      /\bmpbse portal results time table rti contact us\b/,
      /\brecruitment notifications exam schedule interview schedule postwise syllabus physical efficiency tests/,
      /\bhome about us about nta about nic information information bulletin/,
      /\bhome about nta information information bulletin syllabus universities archive/,
      /\bpublic notices information bulletin syllabus universities\b/,
      /\bhome annual results old\b/,
      /\bcandidates corner e services/
    ];
    if (menuPatterns.some(pattern=>pattern.test(title))) return true;
    const navTerms = title.match(/\b(home|about us|about nta|contact us|faq|help desk|payment related|universities|archive|syllabus|information bulletin|public notices|current vacancies|call letters|summer placements|research internship|rosters|rti)\b/g) || [];
    if (navTerms.length >= 3 && title.split(" ").length > 7) return true;
    // These pages are generally site navigation, contact, FAQ, archive, or index pages,
    // not individual exam announcements.
    if (/\/(faq|contact-us|contactus|about-nta|archive|index|home)(\.html)?(\?|$|#)/.test(url)) return true;
    if (/^(home|about us|contact us|faq|help desk|latest updates|official website|read more|click here)$/.test(title)) return true;
    return false;
  };
  const alertTimestamp = item => item.telegram_sent_at || item.detected_at || item.published || item.date || "";
  const authorityKey = item => {
    const raw=String(item.source_name||item.authority||item.source_id||"").toLocaleLowerCase().normalize("NFKC").trim();
    const host=(()=>{try{return new URL(item.url||item.official_url||item.source_url,location.href).hostname.toLowerCase().replace(/^www\./,"")}catch(_){return ""}})();
    const aliases=[
      [/\b(?:upsc|union public service commission)\b/i,"upsc"],
      [/\b(?:ssc|staff selection commission)\b/i,"ssc"],
      [/\b(?:ibps|institute of banking personnel selection)\b/i,"ibps"],
      [/\b(?:sbi|state bank of india)\b/i,"sbi"],
      [/\b(?:rbi|reserve bank of india)\b/i,"rbi"]
    ];
    for(const [pattern,key] of aliases)if(pattern.test(raw))return key;
    return host||raw.replace(/\b(active|current|openings?|recruitment|examinations?|notices?|official|website|portal|updates?)\b/g," ").replace(/\s+/g," ").trim();
  };
  const identity = item => {
    const rawUrl=item.url||item.official_url||"";
    if(isPib(item)){
      try{
        const prid=new URL(rawUrl,location.href).searchParams.get("PRID");
        if(prid)return "pib-prid:"+prid;
      }catch(_){}
    }
    // A notice is identified by its own official URL, not its headline.
    // This preserves separate notices with identical titles from the same authority.
    try{
      const u=new URL(rawUrl,location.href);u.hash="";
      for(const key of [...u.searchParams.keys()]){
        if(/^(utm_.+|fbclid|gclid|dclid|msclkid|yclid|mc_cid|mc_eid|ref_src)$/i.test(key))u.searchParams.delete(key);
      }
      u.searchParams.sort();
      u.hostname=u.hostname.toLowerCase();
      if(u.hostname.startsWith("www."))u.hostname=u.hostname.slice(4);
      while(u.pathname.length>1&&u.pathname.endsWith("/"))u.pathname=u.pathname.slice(0,-1);
      return "notice-url:"+u.origin+u.pathname+(u.search||"");
    }catch(_){}
    return normalizedTitle(item)+"|"+authorityKey(item)+"|"+String(item.category||"").toLowerCase().trim();
  };
  const uniqueItems = items => {
    const keys=new Set();
    return items.filter(item=>{
      if(isNoise(item))return false;
      const raw=String(item.url||item.official_url||item.source_url||"");
      let key=raw;
      try{
        const u=new URL(raw,location.href);u.hash="";
        for(const k of [...u.searchParams.keys()])if(/^(utm_.+|fbclid|gclid|mc_cid|mc_eid|ref|source)$/i.test(k))u.searchParams.delete(k);
        u.searchParams.sort();u.hostname=u.hostname.toLowerCase().replace(/^www\./,"");u.pathname=u.pathname.replace(/\/+$/,"")||"/";
        key=u.origin+u.pathname+(u.search||"");
      }catch(_){}
      if(!key)key=identity(item);
      if(keys.has(key))return false;
      keys.add(key);return true;
    });
  };
  const readSeen = () => {
    try { const x=JSON.parse(localStorage.getItem(STORAGE_KEY)||"[]"); return new Set(Array.isArray(x)?x:[]); }
    catch (_) { return new Set(); }
  };
  const writeSeen = (seen) => { try { localStorage.setItem(STORAGE_KEY, JSON.stringify([...seen].slice(-MAX_SEEN))); } catch (_) {} };
  const ui = document.createElement("div");
  ui.id = "grh-live-alerts";
  ui.innerHTML = '<button type="button" class="grh-bell" aria-expanded="false" aria-controls="grh-alert-panel" aria-label="Open latest official updates"><span aria-hidden="true">🔔</span><span class="grh-bell-label">Live updates</span><span class="grh-badge" hidden>0</span></button><section id="grh-alert-panel" class="grh-alert-panel" hidden aria-label="Latest official updates"><header><div><strong>Latest official updates</strong><small>From the GoResultHub official-source checker</small></div><button type="button" class="grh-enable-notifications">Subscribe to alerts</button><button type="button" class="grh-close" aria-label="Close updates">×</button></header><p class="grh-alert-status" aria-live="polite">Checking for updates…</p><div class="grh-alert-list"></div><footer>Updates appear after the checker detects them. Always confirm details on the issuing authority’s website.</footer></section><div class="grh-toast-stack" aria-live="polite" aria-atomic="false"></div>';
  document.body.appendChild(ui);
  const bell = $(".grh-bell"), panel = $("#grh-alert-panel"), list = $(".grh-alert-list"), status = $(".grh-alert-status"), badge = $(".grh-badge"), stack = $(".grh-toast-stack");
  let seen = readSeen(), initialized = false, unread = 0, busy = false;
  const allItems = [];
  function updateBadge() {
    badge.textContent = String(unread);
    badge.hidden = unread < 1;
  }
  function renderPanel(items) {
    const current = items.slice(0, 12);
    list.innerHTML = current.length ? current.map(item => {
      const url="https://goresulthub.com/updates/"+encodeURIComponent(item.id||"")+".html";
      const date=item.published || item.detected_at || "";
      const description=String(item.description || item.exam || "Open this update for full details.").replace(/\s+/g," ").trim();
      const shortDescription=description.length>125?description.slice(0,122).trimEnd()+"…":description;
      return '<article class="grh-alert-item '+itemKindClass(item)+'"><span class="grh-alert-type">'+esc(categoryName(item.category))+'</span><span class="grh-alert-kind">'+itemKindLabel(item)+'</span><strong>'+esc(cleanTitle(item))+'</strong><p class="grh-alert-description">'+esc(shortDescription)+'</p><small>'+esc(item.source_name || item.authority || "Official source")+(date?' · '+esc(date):'')+'</small>'+(url?'<a href="'+esc(url)+'" target="_blank" rel="noopener noreferrer">View on GoResultHub ↗</a>':'<span class="grh-no-link">Official link not available in feed</span>')+'</article>';
    }).join("") : '<p class="grh-alert-empty">No updates have been indexed yet. Keep this page open; the panel checks the published feed periodically.</p>';
  }
  function toast(item) {
    // Never cover the page on phones or while the privacy choice is open; the bell shows the count.
    if (matchMedia("(max-width:680px)").matches || document.body.classList.contains("grh-consent-open")) return;
    const url="https://goresulthub.com/updates/"+encodeURIComponent(item.id||"")+".html";
    const node=document.createElement("article");
    node.className="grh-toast "+itemKindClass(item);
    const description=String(item.description || item.exam || "Open this update for full details.").replace(/\s+/g," ").trim();
    const shortDescription=description.length>95?description.slice(0,92).trimEnd()+"…":description;
    node.innerHTML='<div class="grh-toast-top"><span>'+itemKindLabel(item)+'</span><button type="button" aria-label="Dismiss">×</button></div><strong>'+esc(cleanTitle(item))+'</strong><small>'+esc(shortDescription)+'</small><small>'+esc(item.source_name || item.authority || "Official source")+' · '+esc(categoryName(item.category))+'</small>'+(url?'<a href="'+esc(url)+'" target="_blank" rel="noopener noreferrer">View update ↗</a>':'');
    node.querySelector("button").addEventListener("click",()=>node.remove());
    // Keep one shared popup only; replace the previous alert instead of stacking duplicates.
    stack.replaceChildren(node);
    window.setTimeout(()=>node.remove(),12000);
  }
  async function poll() {
    if (busy) return;
    busy = true;
    try {
      // Cheap heartbeat first: skip the 1.8 MB feed download when nothing changed.
      let currentHash = "";
      try {
        const vr = await fetch("data/version.json?v=" + Date.now(), { cache: "no-store" });
        if (vr.ok) { const vj = await vr.json(); currentHash = String(vj.hash || ""); }
      } catch (_) {}
      if (initialized && currentHash && currentHash === lastHash) {
        status.textContent = allItems.length + " indexed updates · last checked " + new Date().toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"});
        return;
      }
      const fetchFeed=async url=>{
        const response=await fetch(url+"?v="+Date.now(),{cache:"no-store"});
        if(!response.ok)throw new Error("Feed request failed ("+response.status+")");
        const value=await response.json();
        if(!Array.isArray(value))throw new Error("Feed format was not recognised");
        return value;
      };
      const feedResults=await Promise.allSettled([fetchFeed(FEED_URL)]);
      const successfulFeeds=feedResults.filter(result=>result.status==="fulfilled");
      if(!successfulFeeds.length)throw new Error("Both live feeds failed");
      if(successfulFeeds.length===1)lastHash=currentHash;
      const data=successfulFeeds.flatMap(result=>result.value).filter(item=>!isPib(item));
      const sorted=uniqueItems(data).sort((a,b)=>String(alertTimestamp(b)).localeCompare(String(alertTimestamp(a)))||priorityScore(a)-priorityScore(b));
      allItems.splice(0,allItems.length,...sorted);
      renderPanel(allItems);
      status.textContent=data.length+" indexed updates · last checked "+new Date().toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"});
      if(!initialized) {
        // On first page load, surface recent items from the latest checker window too. Otherwise,
        // visitors who open the site after the scheduled scan never see alerts
        // for updates that arrived before they opened the page.
        const now=Date.now();
        const recent=sorted.filter(item=>{
          if(isPib(item) || item.archive===true || isNoise(item)) return false;
          const detected=Date.parse(alertTimestamp(item));
          return Number.isFinite(detected) && detected<=now && now-detected<=24*60*60*1000 && !seen.has(identity(item));
        });
        // No popup on arrival: recent items are counted on the bell instead.
        const recentKeys=new Set(recent.map(identity));
        data.forEach(item=>{if(!recentKeys.has(identity(item)))seen.add(identity(item));});
        writeSeen(seen);
        unread=recent.length;
        updateBadge();
        if(recent.length) status.textContent=recent.length+" recent update"+(recent.length===1?"":"s")+" in the last 24 hours";
        initialized=true;
      } else {
        const fresh=[];
        for(const item of sorted) {
          const id=identity(item);
          if(isPib(item) || item.archive===true || isNoise(item)) continue;
          if(!seen.has(id))fresh.push(item);
        }
        if(fresh.length) {
          // Surface one unseen item per poll. Do not mark the rest as seen before
          // they have had their own popup; otherwise batch deliveries disappear.
          const next=fresh[0];
          toast(next);
          seen.add(identity(next));
          unread=Math.max(0,fresh.length-1);
          updateBadge();
          status.textContent=fresh.length>1?(fresh.length-1)+" more update"+(fresh.length-1===1?"":"s")+" waiting · "+new Date().toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"}):"New update surfaced · "+new Date().toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"});
          if("Notification" in window && Notification.permission==="granted") {
            try {
              const n=new Notification("GoResultHub: "+categoryName(next.category),{body:next.title||"A new official exam update was detected.",icon:"favicon.ico"});
              n.onclick=()=>{window.focus();const url="https://goresulthub.com/updates/"+encodeURIComponent(next.id||"")+".html";window.open(url,"_blank","noopener");n.close();};
            } catch (_) {}
          }
          writeSeen(seen);
        } else {
          unread=0;
          updateBadge();
        }
      }
    } catch (_) {
      status.textContent="Could not refresh the updates feed. It will retry automatically.";
    } finally { busy=false; }
  }
  bell.addEventListener("click",()=>{
    // The floating button doubles as a "dismiss all" control whenever
    // the panel or toast popups are visible. Never reveal another toast
    // as a side effect of dismissing the current notifications.
    const hasVisibleNotifications=!panel.hidden||stack.children.length>0;
    if(hasVisibleNotifications){
      panel.hidden=true;
      stack.replaceChildren();
      bell.setAttribute("aria-expanded","false");
      unread=0;
      updateBadge();
      return;
    }
    panel.hidden=false;
    bell.setAttribute("aria-expanded","true");
    unread=0;
    updateBadge();
    renderPanel(allItems);
  });
  $(".grh-enable-notifications").addEventListener("click",async()=>{
    const button=$(".grh-enable-notifications");
    button.disabled=true;
    try{
      const message=await window.GoResultHubLiveAlerts.requestPermission();
      status.textContent=message+" Keep GoResultHub open to receive live alerts; background push requires a push server.";
      button.textContent=("Notification" in window && Notification.permission==="granted")?"Subscribed ✓":"Subscribe to alerts";
    }catch(error){status.textContent="Could not enable browser alerts. Check your browser permissions.";}
    finally{button.disabled=false;}
  });
  $(".grh-close").addEventListener("click",()=>{panel.hidden=true;bell.setAttribute("aria-expanded","false");});
  document.addEventListener("click",(event)=>{
    if(!ui.contains(event.target)){panel.hidden=true;bell.setAttribute("aria-expanded","false");}
  });
  document.addEventListener("visibilitychange",()=>{if(!document.hidden)poll();});
  window.addEventListener("focus",poll);
  window.addEventListener("online",poll);
  poll();
  window.setInterval(poll,POLL_MS);
  window.GoResultHubLiveAlerts={
    requestPermission: async () => {
      if(!("Notification" in window)) return "This browser does not support desktop notifications.";
      if(Notification.permission==="granted") return "Desktop notifications are already enabled.";
      if(Notification.permission==="denied") return "Notifications are blocked in your browser settings.";
      const result=await Notification.requestPermission();
      return result==="granted"?"Desktop notifications enabled.":"Desktop notifications were not enabled.";
    }
  };
})();