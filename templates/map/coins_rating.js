    // map.html part (owner: B; A's additions are marked A:): coins for a find, and rating a treasure.
    // Included into map.html's one <script> when the page is built, so every part shares the same
    // variables, in this order. No Jinja tags in here (they would be run by Flask).
    // ------------------------------------------------------------ coins

    // Python decides whether you really are within 20 m and pays the coins
    // (/api/treasures/<id>/claim). We only say where we are, and ask once per treasure.
    const coinInfo = document.getElementById("coinInfo");
    const triedClaim = new Set();  // treasure ids we already asked about
    const claimNotes = new Map();  // treasure id -> why it paid no coins (shown next to "You found")

    function foundText(name, treasureId) {
      const note = claimNotes.get(treasureId);
      return `You found ${name}` + (note ? ` · ${note}` : "");
    }

    function showBalance(balance, earned) {
      coinInfo.textContent = `${balance} coins` + (earned ? `  (+${earned})` : "");
      coinInfo.hidden = false;
    }

    async function loadBalance() {
      try {
        const res = await fetch("/api/coins");
        if (res.ok) showBalance((await res.json()).balance);
      } catch (err) {
        console.error("Coin balance failed:", err);
      }
    }
    loadBalance();

    // ------------------------------------------------------------ rating (B)

    const rateBox = document.getElementById("rateBox");
    const rateMsg = document.getElementById("rateMsg");
    const rateStars = [...rateBox.querySelectorAll(".rate-star")];
    let rateId = null;

    function paintStars(n) {
      rateStars.forEach((b, i) => b.classList.toggle("is-on", i < n));
    }

    function showRateBox(treasureId, name) {
      rateId = treasureId;
      document.getElementById("rateName").textContent = name;
      const mine = ratingsById.get(treasureId)?.mine;
      paintStars(mine || 0);
      rateMsg.textContent = mine ? `You gave it ${mine} ★. Tap to change.` : "Tap a star.";
      rateBox.hidden = false;
    }

    rateStars.forEach((button) => {
      button.addEventListener("mouseenter", () => paintStars(Number(button.dataset.stars)));
      button.addEventListener("mouseleave", () => paintStars(ratingsById.get(rateId)?.mine || 0));
      button.addEventListener("click", async () => {
        if (rateId === null) return;
        const stars = Number(button.dataset.stars);
        rateMsg.textContent = "Saving…";
        try {
          const res = await fetch(`/api/treasures/${rateId}/rating`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ stars })
          });
          const data = await res.json();
          if (!res.ok) throw new Error(data.error || "Could not save your rating");
          ratingsById.set(rateId, { rating: { average: data.average, count: data.count }, mine: data.mine });
          paintStars(data.mine);
          rateMsg.textContent = `Thanks! ${starsText(data)}`;
          if (selectedTreasure && selectedTreasure.id === rateId) showBoardStars(rateId);
        } catch (err) {
          rateMsg.textContent = err.message;
        }
      });
    });

    // A: arrived at a treasure with a collectible you don't have yet: the celebration
    // (templates/_celebrate.html) collects it and asks camera or skip. Python checks the 20 m.
    function maybeCelebrate(treasureId, name, lat, lon) {
      const info = infoById.get(treasureId);
      if (!info || !info.collectible || info.collected || !window.celebrateCollectible) return;
      info.collected = true;  // ask once, even if this runs again on the next GPS update
      window.celebrateCollectible(treasureId, name, lat, lon)
        .then(isNew => { if (!isNew) info.collected = false; })
        .catch(err => { info.collected = false; console.error("Collectible failed:", err); });
    }

    // ------------------------------------------------------------ B: the reward card
    // "+18 coins!" with the lines Python wrote (rewards.reward_lines): the treasure's value, the
    // bonus for a lonely treasure, prizes from other players, and the hider's share.
    const rewardBox = document.getElementById("reward");
    function rewardLine(text, coins) {
      const item = document.createElement("li");
      const words = document.createElement("span");
      words.textContent = text;
      const amount = document.createElement("strong");
      amount.textContent = coins > 0 ? `+${coins}` : `${coins}`;
      amount.classList.toggle("is-minus", coins < 0);
      item.append(words, amount);
      return item;
    }
    function coinBurst() {
      const burst = document.getElementById("rewardBurst");
      burst.replaceChildren();
      for (let i = 0; i < 14; i++) {
        const coin = document.createElement("span");
        coin.className = "sprite sprite--coin reward__coin";
        const angle = (i / 14) * Math.PI * 2;
        coin.style.setProperty("--x", `${Math.round(Math.cos(angle) * (90 + (i % 3) * 30))}px`);
        coin.style.setProperty("--y", `${Math.round(Math.sin(angle) * (70 + (i % 2) * 30))}px`);
        coin.style.setProperty("--d", `${(i % 4) * 40}ms`);
        burst.append(coin);
      }
    }
    function countUp(node, to) {
      const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      if (reduce || to <= 0) { node.textContent = `+${to}`; return; }
      const start = performance.now();
      const step = now => {
        const share = Math.min(1, (now - start) / 700);
        node.textContent = `+${Math.round(to * share)}`;
        if (share < 1) requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    }
    function showReward(name, data) {
      const reward = data.reward;
      if (!reward || !rewardBox) return Promise.resolve();
      document.getElementById("rewardName").textContent = name;
      countUp(document.getElementById("rewardTotal"), reward.total);
      document.getElementById("rewardLines").replaceChildren(
        ...reward.lines.map(line => rewardLine(line.text, line.coins)));
      const hider = document.getElementById("rewardHider");
      hider.textContent = reward.hider && reward.hider_coins
        ? `${reward.hider} hid this one and gets +${reward.hider_coins} too. Hide your own to earn the same!`
        : "";
      hider.hidden = !hider.textContent;
      document.getElementById("rewardBalance").textContent = `You now have ${data.balance} coins`;
      coinBurst();
      rewardBox.hidden = false;
      const ok = document.getElementById("rewardOk");
      ok.focus();
      return new Promise(resolve => {
        const close = () => {
          rewardBox.hidden = true;
          ok.removeEventListener("click", close);
          resolve();
        };
        ok.addEventListener("click", close);
      });
    }

    async function claimCoins(treasureId, name, lat, lon) {
      if (triedClaim.has(treasureId)) return;
      triedClaim.add(treasureId);
      try {
        const res = await fetch(`/api/treasures/${treasureId}/claim`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ lat, lon, accuracy: window.gpsAccuracy ?? null })
        });
        const data = await res.json();
        if (res.ok) {
          claimNotes.delete(treasureId);
          showBalance(data.balance, data.coins_earned);
          for (const chain of data.chains_completed || []) {  // B: this find finished a riddle chain
            coinInfo.textContent += ` · riddle chain "${chain.title}" solved: +${chain.bonus}`;
          }
          collectPin(treasureId);
          showRateBox(treasureId, name);
          // B: the reward card first (why it paid what it paid), then any collectible
          showReward(name, data).then(() => maybeCelebrate(treasureId, name, lat, lon));
        } else {
          if (res.status === 409) {  // you had already found it
            collectPin(treasureId);
            showRateBox(treasureId, name);
            maybeCelebrate(treasureId, name, lat, lon);  // a collectible added after your first visit
          }
          // Refused: say why (you hid it yourself, you already found it, ...) instead of staying silent.
          claimNotes.set(treasureId, data.error || "No coins this time.");
          if (res.status === 400) triedClaim.delete(treasureId);  // e.g. too far: allow another try
        }
        if (treasureId === huntId) statusBox.textContent = foundText(name, treasureId);
      } catch (err) {
        triedClaim.delete(treasureId);  // network problem: try again on the next update
        console.error("Claim failed:", err);
      }
    }

