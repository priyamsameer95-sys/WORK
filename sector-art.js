/* Editorial art follows existing catalogue topics; unknown topics remain neutral. */
(() => {
  "use strict";
  const visual = {"sectors":{"1":{"title":"Atmosphere & climate","palette":["#007B93","#004B5B","#A8D2DA","#E8F3F5"]},"2":{"title":"Earth & water","palette":["#087F60","#034A38","#ABD3C9","#E9F3F1"]},"3":{"title":"Agriculture & food","palette":["#B77808","#684300","#E7D1AB","#F9F3E9"]},"4":{"title":"Maps & satellite","palette":["#C64C27","#782610","#ECC2B6","#FAEFEC"]},"5":{"title":"Mobility & built world","palette":["#375F8A","#183854","#BBC9D7","#EDF1F4"]},"6":{"title":"Government & law","palette":["#593AA1","#35216A","#C7BCDF","#F0EDF7"]},"7":{"title":"Population, learning & statistics","palette":["#B13E73","#721E48","#E4BDCF","#F8EEF2"]},"8":{"title":"Finance, economy & commerce","palette":["#176B3B","#093F22","#B0CDBC","#EAF2ED"]},"9":{"title":"Energy & industry","palette":["#C96312","#783606","#EDCAAE","#FAF1EA"]},"10":{"title":"Life sciences & health","palette":["#1818F0","#0D0D94","#B0B0FA","#EAEAFE"]},"11":{"title":"Science & space","palette":["#4353BB","#202A72","#BFC5E8","#EEF0F9"]},"12":{"title":"Digital systems","palette":["#7F3CC9","#492176","#D3BDED","#F3EDFA"]},"13":{"title":"Culture & media","palette":["#AE3652","#6F1E31","#E3BBC4","#F8EDEF"]}},"categories":{"weather":{"id":"CI-02","title":"Weather","sector":1},"climate":{"id":"CI-03","title":"Climate","sector":1},"air":{"id":"CI-05","title":"Air quality","sector":1},"hazards":{"id":"CI-11","title":"Disasters & alerts","sector":1},"water":{"id":"CI-01","title":"Water","sector":2},"environment":{"id":"CI-04","title":"Environment","sector":2},"oceans":{"id":"CI-09","title":"Oceans","sector":2},"animals":{"id":"CI-06","title":"Animals","sector":3},"farming":{"id":"CI-07","title":"Agriculture","sector":3},"food":{"id":"CI-28","title":"Food & drink","sector":3},"geography":{"id":"CI-12","title":"Maps & places","sector":4},"satellite":{"id":"CI-46","title":"Satellite data","sector":4},"transport":{"id":"CI-13","title":"Transport","sector":5},"travel":{"id":"CI-14","title":"Travel","sector":5},"housing":{"id":"CI-17","title":"Housing & land","sector":5},"government":{"id":"CI-15","title":"Government","sector":6},"law":{"id":"CI-16","title":"Law","sector":6},"population":{"id":"CI-22","title":"People & society","sector":7},"education":{"id":"CI-24","title":"Education","sector":7},"statistics":{"id":"CI-44","title":"Statistics","sector":7},"business":{"id":"CI-18","title":"Business","sector":8},"finance":{"id":"CI-19","title":"Finance","sector":8},"economy":{"id":"CI-20","title":"Economy","sector":8},"jobs":{"id":"CI-21","title":"Jobs","sector":8},"commerce":{"id":"CI-26","title":"Commerce","sector":8},"crypto":{"id":"CI-42","title":"Crypto & blockchain","sector":8},"energy":{"id":"CI-08","title":"Energy","sector":9},"industry":{"id":"CI-27","title":"Industry","sector":9},"health":{"id":"CI-23","title":"Health","sector":10},"space":{"id":"CI-10","title":"Space","sector":11},"science":{"id":"CI-25","title":"Science","sector":11},"code":{"id":"CI-29","title":"Developer tools","sector":12},"security":{"id":"CI-30","title":"Security","sector":12},"ai":{"id":"CI-31","title":"AI & language","sector":12},"communications":{"id":"CI-32","title":"Communication","sector":12},"productivity":{"id":"CI-41","title":"Productivity","sector":12},"data":{"id":"CI-43","title":"Data catalogs","sector":12},"culture":{"id":"CI-33","title":"Arts & culture","sector":13},"games":{"id":"CI-34","title":"Games & comics","sector":13},"sports":{"id":"CI-35","title":"Sports & fitness","sector":13},"music":{"id":"CI-36","title":"Music","sector":13},"film":{"id":"CI-37","title":"Film & video","sector":13},"books":{"id":"CI-38","title":"Books & words","sector":13},"news":{"id":"CI-39","title":"News","sector":13},"photos":{"id":"CI-40","title":"Photography","sector":13},"lifestyle":{"id":"CI-45","title":"Lifestyle","sector":13}},"aliases":{"addresses":"geography","agriculture":"farming","agriculture & food":"farming","ai":"ai","ai & language":"ai","ai-language":"ai","air":"air","air quality":"air","air quality & climate":"air","air-quality":"air","animals":"animals","anime":"games","anti-malware":"security","aqi":"air","art":"culture","art & design":"culture","artificial intelligence":"ai","arts & culture":"culture","arts-culture":"culture","astronomy":"space","audio":"music","authentication":"security","authentication & authorization":"security","banking":"finance","banks":"finance","biodiversity":"environment","blockchain":"crypto","books":"books","books & words":"books","books-words":"books","business":"business","calendar":"productivity","careers":"jobs","census":"population","climate":"climate","climate change":"climate","cloud storage & file sharing":"productivity","code":"code","coding":"code","comics":"games","commerce":"commerce","communication":"communications","communications":"communications","companies":"business","connectivity":"communications","conservation":"environment","continuous integration":"code","corporate":"business","crops":"farming","crypto":"crypto","crypto & blockchain":"crypto","crypto-blockchain":"crypto","cryptocurrency":"crypto","culture":"culture","culture & archives":"culture","culture & heritage":"culture","currency exchange":"finance","cybersecurity":"security","data catalogs":"data","data validation":"code","data-catalogs":"data","demographics":"population","design":"culture","developer tools":"code","developer-tools":"code","development":"code","dictionaries":"books","dictionary":"books","disaster alerts":"hazards","disaster risk":"hazards","disasters":"hazards","disasters & alerts":"hazards","disasters-alerts":"hazards","documents":"productivity","documents & productivity":"productivity","ecology":"environment","ecommerce":"commerce","economics":"economy","economy":"economy","economy & finance":"economy","education":"education","electricity":"energy","email":"communications","emergencies":"hazards","employment":"jobs","energy":"energy","energy & prices":"energy","entertainment":"film","environment":"environment","environmental noise":"environment","events":"productivity","farming":"farming","film":"film","film & video":"film","film-video":"film","finance":"finance","finance & banking":"finance","fitness":"sports","flights":"travel","floods & hazards":"hazards","food":"food","food & drink":"food","food-drink":"food","forecast":"weather","fuel prices":"energy","games":"games","games & comics":"games","games-comics":"games","gaming":"games","gas networks":"energy","geocoding":"geography","geography":"geography","geoscience":"geography","glaciers":"climate","government":"government","grants & procurement":"government","groundwater":"water","hazards":"hazards","health":"health","healthcare":"health","hobbies":"lifestyle","households":"population","housing":"housing","housing & land":"housing","housing-land":"housing","hydrology":"water","images":"photos","indicators":"statistics","industrial designs":"law","industry":"industry","jobs":"jobs","jobs & skills":"jobs","journalism":"news","justice":"law","labor":"jobs","labour":"jobs","land & vegetation":"environment","language":"ai","law":"law","law & publications":"law","learning":"education","legal":"law","legislation":"law","lifestyle":"lifestyle","living conditions":"population","local services":"government","machine learning":"ai","manufacturing":"industry","maps":"geography","maps & boundaries":"geography","maps & geography":"geography","maps & places":"geography","maps-places":"geography","marine biodiversity":"oceans","marine geology":"oceans","marine pollution":"oceans","maritime activity":"oceans","math":"science","medicine":"health","medicines":"health","meteorology":"weather","mobility":"transport","movies":"film","music":"music","nasa":"space","news":"news","ocean depth mapping":"oceans","oceans":"oceans","official statistics":"statistics","open source projects":"code","parliament":"government","patent":"law","patents":"law","people & society":"population","people-society":"population","personality":"lifestyle","pets":"animals","phone":"communications","photography":"photos","photos":"photos","planning":"housing","politics & legislation":"law","pollution":"air","population":"population","procurement":"government","productivity":"productivity","programming":"code","property & land":"housing","public procurement":"government","public safety":"hazards","public services":"government","real estate":"housing","recipes":"food","remote sensing":"satellite","research":"science","research funding":"science","retail":"commerce","satellite":"satellite","satellite data":"satellite","satellite-data":"satellite","schools":"education","science":"science","science & math":"science","scientific literature":"science","security":"security","shopping":"commerce","social":"communications","social media":"communications","social protection":"population","society":"population","solar energy":"energy","space":"space","sports":"sports","sports & fitness":"sports","sports-fitness":"sports","statistical series":"statistics","statistics":"statistics","tax":"finance","test data":"code","text analysis":"ai","tourism":"travel","tracking":"geography","trade & industry":"industry","trade marks":"law","transit":"transport","transport":"transport","transportation":"transport","travel":"travel","urban services":"government","url shorteners":"code","vehicle":"transport","vehicles":"transport","video":"film","water":"water","water & hazards":"water","water quality":"water","weather":"weather","weather & climate":"weather","wildlife":"animals","कृषि":"farming","पानी":"water","भूजल":"water","मौसम":"weather"}};
  const lookup = value => {
    const key = visual.aliases[String(value || "").trim().toLocaleLowerCase()];
    return key && visual.categories[key] ? {...visual.categories[key], key} : null;
  };
  function artwork(category, master, className) {
    const img = document.createElement("img");
    img.className = className;
    img.alt = "";
    img.setAttribute("aria-hidden", "true");
    img.loading = "lazy";
    img.decoding = "async";
    img.src = master ? `/sector-art/s${category.sector}.jpg` : `/sector-art/${category.id}.png`;
    return img;
  }
  function paint() {
    document.querySelectorAll(".edition-result[data-topic]:not([data-art-ready])").forEach(row => {
      row.dataset.artReady = "true";
      const category = lookup(row.dataset.artTopic) || lookup(row.dataset.topic);
      const link = row.querySelector(".edition-result-link");
      if (!link) return;
      row.classList.add("ci-art-row");
      let image;
      if (category) {
        row.classList.add(`ci-sector-${category.sector}`);
        image = artwork(category, false, "ci-art-locator");
      } else {
        // The catalogue has legacy fallback keys: use the neutral brand mark
        // rather than implying an unverified subject classification.
        row.classList.add("ci-art-neutral");
        image = document.createElement("img");
        image.className = "ci-art-locator";
        image.alt = "";
        image.setAttribute("aria-hidden", "true");
        image.loading = "lazy";
        image.decoding = "async";
        image.src = "/mark.svg";
      }
      link.insertBefore(image, link.querySelector(".edition-chevron"));
    });
    document.querySelectorAll(".ci-record-hero[data-art-topic]:not([data-art-ready])").forEach(hero => {
      hero.dataset.artReady = "true";
      const category = lookup(hero.dataset.artTopic);
      if (!category) return;
      hero.classList.add("ci-art-record", `ci-sector-${category.sector}`);
      hero.append(artwork(category, true, "ci-art-record-image"));
    });
    const path = location.pathname.match(/^\/directory\/topics\/([^/]+)\/?$/);
    const main = document.querySelector("main#content");
    if (path && main && !main.dataset.artReady) {
      main.dataset.artReady = "true";
      const category = lookup(decodeURIComponent(path[1]));
      const heading = main.querySelector("h1");
      if (category && heading) {
        main.classList.add("ci-art-topic", `ci-sector-${category.sector}`);
        heading.before(artwork(category, true, "ci-art-topic-image"));
      }
    }
  }
  let scheduled = false;
  function schedule() {
    if (scheduled) return;
    scheduled = true;
    requestAnimationFrame(() => { scheduled = false; paint(); });
  }
  window.ciSectorArt = Object.freeze({lookup});
  new MutationObserver(schedule).observe(document.documentElement, {childList:true, subtree:true});
  schedule();
})();
