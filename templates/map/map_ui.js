    // map.html part (owner: B): the map's controls, pin kinds and the bottom sheet's heights.
    // Included into map.html's one <script> when the page is built, so every part shares the same
    // variables, in this order. No Jinja tags in here (they would be run by Flask).
    // ------------------------------------------------------------ map controls (design system)

    // Pin kinds: a small round badge under each chest says what kind of treasure it is, by colour
    // AND by its own icon (never colour alone): orange coins = to find, purple gem = rare (a bounty
    // or a player prize), green tick = found by you. Python decides found / bounty / prize.
    function markPinKind(treasureId) {
      const pin = markersById.get(treasureId)?.getElement();
      if (!pin) return;
      const value = valueById.get(treasureId) || {};
      const kind = foundIds.has(treasureId) ? "found"
        : (value.label === "bounty" || value.prize > 0) ? "rare" : "available";
      pin.classList.remove("pin--k-available", "pin--k-rare", "pin--k-found");
      pin.classList.add(`pin--k-${kind}`);
      if (!pin.querySelector(".pin__kind")) {
        const badge = document.createElement("span");
        badge.className = "pin__kind";
        badge.setAttribute("aria-hidden", "true");
        pin.append(badge);
      }
      const words = { available: "to find", rare: "rare", found: "found by you" }[kind];
      const name = markersById.get(treasureId).options.title || "Treasure";
      pin.setAttribute("aria-label", `${name}: ${words}`);
    }

    // ---- the round buttons, top right
    const popovers = ["layersPop", "legendPop"].map(id => document.getElementById(id));
    function openPop(pop, button) {
      const open = pop.hidden;
      popovers.forEach(p => { p.hidden = true; });
      document.querySelectorAll(".map-ctl[aria-controls]").forEach(b => b.setAttribute("aria-expanded", "false"));
      pop.hidden = !open;
      button.setAttribute("aria-expanded", String(open));
      if (open) pop.querySelector("button:not(.map-pop__close)")?.focus();
    }
    document.getElementById("ctlLayers").addEventListener("click", e => openPop(layersPop, e.currentTarget));
    document.getElementById("ctlLegend").addEventListener("click", e => openPop(legendPop, e.currentTarget));
    document.querySelectorAll(".map-pop__close").forEach(close => close.addEventListener("click", () => {
      const pop = document.getElementById(close.dataset.close);
      pop.hidden = true;
      document.querySelector(`[aria-controls="${pop.id}"]`)?.setAttribute("aria-expanded", "false");
      document.querySelector(`[aria-controls="${pop.id}"]`)?.focus();
    }));
    document.addEventListener("keydown", e => {
      if (e.key !== "Escape") return;
      const open = popovers.find(p => !p.hidden);
      if (open) open.querySelector(".map-pop__close").click();
    });

    document.getElementById("ctlRecenter").addEventListener("click", () => {
      if (currentPos) map.setView(currentPos, Math.max(map.getZoom(), 17));
      else statusBox.textContent = "We don't know where you are yet. Allow location, or wait a moment outside.";
    });

    // ---- map style: Satellite (the photos with street names), Standard (the street map),
    // Adventure (the street map, warmer and greener). Remembered on this phone, when it can.
    const standardLayer = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19, attribution: "&copy; OpenStreetMap contributors"
    });
    function setMapStyle(style) {
      const street = style === "standard" || style === "adventure";
      if (street) { satelliteLayer.remove(); standardLayer.addTo(map); }
      else { standardLayer.remove(); satelliteLayer.addTo(map); }
      map.getContainer().classList.toggle("map-style-adventure", style === "adventure");
      document.querySelectorAll(".layer-pick button").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.style === style)));
      try { localStorage.setItem("sq-map-style", style); } catch (err) { /* private mode: not remembered */ }
    }
    document.querySelectorAll(".layer-pick button").forEach(b => b.addEventListener("click", () => setMapStyle(b.dataset.style)));
    try {
      const saved = localStorage.getItem("sq-map-style");
      if (saved === "standard" || saved === "adventure") setMapStyle(saved);
    } catch (err) { /* no storage: stay on satellite */ }

    // ---- the bottom sheet: three heights. Tap the handle to go up a step (and back down from the
    // top); drag it up or down. "Full" is the same as pressing More (trail.js keeps the details).
    const SNAPS = ["peek", "half", "full"];
    const sheetHandle = document.getElementById("sheetHandle");
    function setSnap(snap) {
      sheet.dataset.snap = snap;
      const moreOpen = !sheetMore.hidden;
      if ((snap === "full") !== moreOpen) sheetMoreBtn.click();
      sheetHandle.setAttribute("aria-label", snap === "full" ? "Show less of the route card" : "Show more of the route card");
      sheetHandle.setAttribute("aria-expanded", String(snap !== "peek"));
    }
    sheetHandle.addEventListener("click", () => {
      const at = SNAPS.indexOf(sheet.dataset.snap);
      setSnap(at === SNAPS.length - 1 ? "half" : SNAPS[at + 1]);
    });
    let dragFrom = null;
    sheetHandle.addEventListener("pointerdown", e => { dragFrom = e.clientY; sheetHandle.setPointerCapture(e.pointerId); });
    sheetHandle.addEventListener("pointerup", e => {
      if (dragFrom === null) return;
      const moved = e.clientY - dragFrom;
      dragFrom = null;
      if (Math.abs(moved) < 24) return;  // a tap: the click handler does it
      const at = SNAPS.indexOf(sheet.dataset.snap);
      setSnap(SNAPS[Math.max(0, Math.min(SNAPS.length - 1, at + (moved < 0 ? 1 : -1)))]);
      sheetHandle.dataset.dragged = "1";
    });
    // a drag also fires a click: ignore that one
    sheetHandle.addEventListener("click", e => {
      if (sheetHandle.dataset.dragged) { delete sheetHandle.dataset.dragged; e.stopImmediatePropagation(); }
    }, true);
    // More (in the sheet) and the handle stay in step
    sheetMoreBtn.addEventListener("click", () => {
      const snap = sheetMore.hidden ? "half" : "full";
      if (sheet.dataset.snap !== snap && !(snap === "half" && sheet.dataset.snap === "peek")) sheet.dataset.snap = snap;
    });

    // Leaflet's + and - join the control stack on the right, under the round buttons
    map.zoomControl.setPosition("topright");
    if (!sheetMore.hidden) sheet.dataset.snap = "full";  // More was left open last time
