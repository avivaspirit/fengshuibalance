/* Fengshui Balance — /reels renderer + lightbox (v20261221a)
   Data lives in reels.js (window.FENGSHUI_REELS). Renders bilingual cards
   (data-en/data-th so script.js language toggle keeps working), a video
   lightbox, and VideoObject JSON-LD for SEO. */
(function () {
  "use strict";

  var reels = window.FENGSHUI_REELS || [];
  var grid = document.querySelector("[data-reels-grid]");
  var lightbox = document.querySelector("[data-reels-lightbox]");
  if (!grid || !lightbox) return;

  var PLAY_SVG =
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">' +
    '<path d="M8 5.5v13a1 1 0 0 0 1.53.85l10.2-6.5a1 1 0 0 0 0-1.7L9.53 4.65A1 1 0 0 0 8 5.5z"/></svg>';
  var CLOCK_SVG =
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
    '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 3"/></svg>';

  function fmtDur(sec) {
    sec = Math.round(sec);
    var m = Math.floor(sec / 60);
    var s = sec % 60;
    return (m > 0 ? m + ":" : "0:") + String(s).padStart(2, "0");
  }

  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html != null) n.innerHTML = html;
    return n;
  }

  function card(reel) {
    var art = el("article", "reel-card");
    var btn = el("button", "reel-card__link");
    btn.type = "button";
    btn.setAttribute("aria-label", (reel.titleTh || "") + " — ดูรีล");

    var media = el("div", "reel-card__media");
    var img = el("img");
    img.src = reel.poster;
    img.alt = "ปกรีล " + (reel.titleTh || "");
    img.loading = "lazy";
    img.decoding = "async";
    media.appendChild(img);

    var ep = el("span", "reel-card__ep", "EP" + reel.ep);
    media.appendChild(ep);

    var play = el("span", "reel-card__play", PLAY_SVG);
    play.setAttribute("aria-hidden", "true");
    media.appendChild(play);

    var meta = el("span", "reel-card__dur", CLOCK_SVG + " " + fmtDur(reel.duration));
    media.appendChild(meta);

    btn.appendChild(media);

    var body = el("div", "reel-card__body");
    var title = el("h3", "reel-card__title");
    title.setAttribute("data-en", reel.titleEn || reel.titleTh);
    title.setAttribute("data-th", reel.titleTh);
    title.textContent = reel.titleTh;
    body.appendChild(title);

    var facts = el("p", "reel-card__facts");
    var topic = el("span", "reel-card__topic");
    topic.setAttribute("data-en", reel.topicEn || reel.topicTh);
    topic.setAttribute("data-th", reel.topicTh);
    topic.textContent = reel.topicTh;
    facts.appendChild(topic);
    facts.appendChild(document.createTextNode(" · " + reel.date));
    body.appendChild(facts);

    if (reel.caption) {
      var cap = el("p", "reel-card__caption");
      cap.setAttribute("data-en", reel.caption);
      cap.setAttribute("data-th", reel.caption);
      cap.textContent = reel.caption;
      body.appendChild(cap);
    }

    btn.appendChild(body);
    btn.addEventListener("click", function () {
      openLightbox(reel);
    });
    art.appendChild(btn);
    return art;
  }

  var lbVideo = lightbox.querySelector("[data-reels-video]");
  var lbTitle = lightbox.querySelector("[data-reels-title]");
  var lbCaption = lightbox.querySelector("[data-reels-caption]");

  function openLightbox(reel) {
    lbVideo.src = reel.video;
    lbVideo.poster = reel.poster;
    lbTitle.setAttribute("data-en", reel.titleEn || reel.titleTh);
    lbTitle.setAttribute("data-th", reel.titleTh);
    lbTitle.textContent = reel.titleTh;
    if (reel.caption) {
      lbCaption.textContent = reel.caption;
      lbCaption.hidden = false;
    } else {
      lbCaption.hidden = true;
    }
    lightbox.classList.add("is-open");
    lightbox.removeAttribute("hidden");
    document.body.style.overflow = "hidden";
    try {
      var p = lbVideo.play();
      if (p && p.catch) p.catch(function () {});
    } catch (e) {}
  }

  function closeLightbox() {
    lbVideo.pause();
    lbVideo.removeAttribute("src");
    lbVideo.load();
    lightbox.classList.remove("is-open");
    lightbox.setAttribute("hidden", "");
    document.body.style.overflow = "";
  }

  lightbox.querySelector("[data-reels-close]").addEventListener("click", closeLightbox);
  lightbox.querySelector("[data-reels-backdrop]").addEventListener("click", closeLightbox);
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && !lightbox.hidden) closeLightbox();
  });
  lbVideo.addEventListener("ended", function () {
    /* keep open — let the user replay or close */
  });

  reels.forEach(function (r) {
    grid.appendChild(card(r));
  });

  /* VideoObject JSON-LD from the same data — single source of truth */
  try {
    var origin = location.origin;
    var items = reels.map(function (r, i) {
      var posterUrl = r.poster.charAt(0) === "/" ? origin + r.poster : origin + "/" + r.poster;
      return {
        "@type": "ListItem",
        position: i + 1,
        item: {
          "@type": "VideoObject",
          name: r.titleTh,
          description: r.caption || r.titleTh,
          thumbnailUrl: posterUrl,
          uploadDate: r.date,
          duration: "PT" + r.duration + "S",
          contentUrl: r.video,
          embedUrl: origin + "/reels.html"
        }
      };
    });
    var ld = document.createElement("script");
    ld.type = "application/ld+json";
    ld.textContent = JSON.stringify({
      "@context": "https://schema.org",
      "@type": "ItemList",
      name: "รีลส์ฮวงจุ้ย Fengshui Balance",
      itemListElement: items
    });
    document.head.appendChild(ld);
  } catch (e) {}
})();
