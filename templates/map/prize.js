    // map.html part (owner: B): prizes on the treasure's info board (rewards.py, prize_api.py).
    // Included into map.html's one <script> when the page is built, so every part shares the same
    // variables, in this order. No Jinja tags in here (they would be run by Flask).
    // ------------------------------------------------------------ prizes

    // Any player can put some of their coins on a treasure; the next player who finds it wins them.
    // Python checks your coins and the limits and writes every message; the page only shows them.
    const prizeBox = document.getElementById("boardPrize");
    const prizeNote = document.getElementById("boardPrizeNote");
    const prizeMsg = document.getElementById("boardPrizeMsg");
    const prizeAsk = document.getElementById("boardPrizeAsk");
    const prizeButtons = [...prizeBox.querySelectorAll("[data-prize]")];
    let prizeLoggedIn = false;
    fetch("/api/coins").then(res => { prizeLoggedIn = res.ok; }).catch(() => {});

    function showBoardPrize(treasureId) {
      const value = valueById.get(treasureId) || {};
      prizeNote.textContent = value.prize_note || "";
      prizeNote.hidden = !value.prize_note;
      prizeAsk.hidden = !prizeLoggedIn;
      prizeMsg.textContent = "";
      prizeBox.hidden = !(value.prize_note || prizeLoggedIn);
    }

    prizeButtons.forEach(button => {
      button.addEventListener("click", async () => {
        if (!selectedTreasure) return;
        const id = selectedTreasure.id;
        prizeButtons.forEach(b => { b.disabled = true; });
        prizeMsg.textContent = "Adding your prize…";
        try {
          const res = await fetch(`/api/treasures/${id}/prize`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ coins: Number(button.dataset.prize) })
          });
          const data = await res.json();
          if (!res.ok) throw new Error(data.error || "Could not add the prize");
          valueById.set(id, { ...(valueById.get(id) || {}), prize: data.pot, prize_note: data.note });
          if (selectedTreasure && selectedTreasure.id === id) showBoardPrize(id);
          prizeMsg.textContent = `Done: ${data.added} of your coins are waiting there for the next finder.`;
          if (data.balance !== null) showBalance(data.balance);
          markPrize(id, data.pot);
        } catch (err) {
          prizeMsg.textContent = err.message;
        } finally {
          prizeButtons.forEach(b => { b.disabled = false; });
        }
      });
    });

    // A treasure with a prize waiting gets a little "+20" flag on its pin.
    function markPrize(treasureId, pot) {
      const pin = markersById.get(treasureId)?.getElement();
      if (!pin) return;
      pin.querySelector(".pin__prize")?.remove();
      pin.classList.toggle("pin--prize", pot > 0);
      if (pot > 0 && !foundIds.has(treasureId)) {
        const flag = document.createElement("span");
        flag.className = "pin__prize";
        flag.textContent = `+${pot}`;
        pin.append(flag);
      }
    }
