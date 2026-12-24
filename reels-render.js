/* Fengshui Balance — /reels interactive controller (v20261224a)
   Works with SSR pre-rendered cards in reels.html / en/reels.html (so crawlers
   and AI engines read all 45 titles, captions, and VideoObject JSON-LD without JS).
   Handles lightbox playback, search, and category filter chips. */
(function () {
  "use strict";

  var reels = window.FENGSHUI_REELS || [];
  var byId = {};
  reels.forEach(function (r) { byId[r.id] = r; });

  var grid = document.querySelector("[data-reels-grid]");
  var lightbox = document.querySelector("[data-reels-lightbox]");
  if (!grid || !lightbox) return;

  var lbVideo = lightbox.querySelector("[data-reels-video]");
  var lbTitle = lightbox.querySelector("[data-reels-title]");
  var lbCaption = lightbox.querySelector("[data-reels-caption]");
  var lbWatch = lightbox.querySelector("[data-reels-watch]");
  var lbArticle = lightbox.querySelector("[data-reels-article]");

  function openLightbox(reel) {
    if (!reel) return;
    lbVideo.src = reel.video;
    lbVideo.poster = reel.poster;
    lbTitle.textContent = reel.titleTh;
    var text = reel.captionClean || reel.caption || "";
    if (text) {
      lbCaption.textContent = text;
      lbCaption.hidden = false;
    } else {
      lbCaption.hidden = true;
    }
    if (lbWatch && reel.watchUrl) {
      lbWatch.href = reel.watchUrl;
      lbWatch.hidden = false;
    }
    if (lbArticle) {
      if (reel.articleUrl) {
        lbArticle.href = reel.articleUrl;
        lbArticle.hidden = false;
      } else {
        lbArticle.hidden = true;
      }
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

  grid.addEventListener("click", function (e) {
    var trigger = e.target.closest("[data-open-reel]");
    if (!trigger) return;
    e.preventDefault();
    openLightbox(byId[trigger.getAttribute("data-open-reel")]);
  });

  lightbox.querySelector("[data-reels-close]").addEventListener("click", closeLightbox);
  lightbox.querySelector("[data-reels-backdrop]").addEventListener("click", closeLightbox);
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && !lightbox.hidden) closeLightbox();
  });

  // Search + category filter
  var search = document.querySelector("[data-reels-search]");
  var chipsWrap = document.querySelector("[data-reels-chips]");
  var emptyEl = document.querySelector("[data-reels-empty]");
  var cards = Array.prototype.slice.call(grid.querySelectorAll(".reel-card"));
  var activeCat = "all";

  function applyFilter() {
    var q = (search && search.value ? search.value.trim().toLowerCase() : "");
    var shown = 0;
    cards.forEach(function (card) {
      var id = card.getAttribute("data-reel-id");
      var r = byId[id] || {};
      var cat = card.getAttribute("data-cat") || "";
      var catOk = activeCat === "all" || cat === activeCat;
      var hay = ((r.titleTh || "") + " " + (r.topicTh || "") + " " + (r.caption || "")).toLowerCase();
      var qOk = !q || hay.indexOf(q) !== -1;
      var vis = catOk && qOk;
      card.style.display = vis ? "" : "none";
      if (vis) shown++;
    });
    if (emptyEl) emptyEl.hidden = shown > 0;
  }

  if (search) search.addEventListener("input", applyFilter);
  if (chipsWrap) {
    chipsWrap.addEventListener("click", function (e) {
      var btn = e.target.closest("[data-cat-filter]");
      if (!btn) return;
      chipsWrap.querySelectorAll("[data-cat-filter]").forEach(function (b) {
        b.classList.remove("is-active");
      });
      btn.classList.add("is-active");
      activeCat = btn.getAttribute("data-cat-filter") || "all";
      applyFilter();
    });
  }
})();
