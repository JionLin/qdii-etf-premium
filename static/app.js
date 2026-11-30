(() => {
  const state = {
    items: [],
    sortKey: "premium_percent",
    sortDir: "desc",
    query: "",
  };

  const els = {
    marketStatus: document.getElementById("marketStatus"),
    updatedAt: document.getElementById("updatedAt"),
    nextRefreshAt: document.getElementById("nextRefreshAt"),
    staleRow: document.getElementById("staleRow"),
    itemCount: document.getElementById("itemCount"),
    tableBody: document.getElementById("tableBody"),
    searchInput: document.getElementById("searchInput"),
    watchlistInput: document.getElementById("watchlistInput"),
    watchlistSaveBtn: document.getElementById("watchlistSaveBtn"),
    watchlistStatus: document.getElementById("watchlistStatus"),
    headers: Array.from(document.querySelectorAll("#premiumTable th[data-key]")),
  };

  function formatNumber(value, digits = 4) {
    if (value === null || value === undefined || Number.isNaN(Number(value))) {
      return "—";
    }
    return Number(value).toFixed(digits);
  }

  function formatTurnover(value) {
    if (value === null || value === undefined || Number.isNaN(Number(value))) {
      return "—";
    }
    const n = Number(value);
    if (Math.abs(n) >= 1e8) {
      return `${(n / 1e8).toFixed(2)}亿`;
    }
    if (Math.abs(n) >= 1e4) {
      return `${(n / 1e4).toFixed(2)}万`;
    }
    return n.toFixed(0);
  }

  function formatDateTime(value) {
    if (!value) {
      return "—";
    }
    const d = new Date(value);
    if (Number.isNaN(d.getTime())) {
      return String(value);
    }
    return d.toLocaleString("zh-CN", { hour12: false, timeZone: "Asia/Shanghai" });
  }

  function filteredItems() {
    const q = state.query.trim().toLowerCase();
    let rows = state.items.slice();
    if (q) {
      rows = rows.filter((item) => {
        const code = String(item.code || "").toLowerCase();
        const name = String(item.name || "").toLowerCase();
        return code.includes(q) || name.includes(q);
      });
    }
    const dir = state.sortDir === "asc" ? 1 : -1;
    const key = state.sortKey;
    rows.sort((a, b) => {
      const av = a[key];
      const bv = b[key];
      if (av === bv) {
        return 0;
      }
      if (av === null || av === undefined) {
        return 1;
      }
      if (bv === null || bv === undefined) {
        return -1;
      }
      if (typeof av === "string" || typeof bv === "string") {
        return String(av).localeCompare(String(bv), "zh-CN") * dir;
      }
      return (av - bv) * dir;
    });
    return rows;
  }

  function renderTable() {
    const rows = filteredItems();
    els.itemCount.textContent = `共 ${rows.length} 只`;
    if (!rows.length) {
      els.tableBody.innerHTML = '<tr><td colspan="8" class="empty">无匹配数据</td></tr>';
      return;
    }
    els.tableBody.innerHTML = rows
      .map((item) => {
        const premium = Number(item.premium_percent);
        const change = Number(item.change_percent);
        const premiumClass = premium >= 0 ? "premium-up" : "premium-down";
        const changeClass = change >= 0 ? "change-up" : "change-down";
        return `
          <tr>
            <td>${item.code ?? "—"}</td>
            <td>${item.name ?? "—"}</td>
            <td class="num">${formatNumber(item.price, 4)}</td>
            <td class="num ${changeClass}">${formatNumber(item.change_percent, 2)}</td>
            <td class="num">${formatNumber(item.iopv, 4)}</td>
            <td class="num ${premiumClass}">${formatNumber(item.premium_percent, 4)}</td>
            <td class="num">${formatTurnover(item.turnover)}</td>
            <td>${item.quote_time ?? "—"}</td>
          </tr>
        `;
      })
      .join("");
  }

  function syncSortHeaders() {
    els.headers.forEach((th) => {
      th.classList.remove("sorted-asc", "sorted-desc");
      if (th.dataset.key === state.sortKey) {
        th.classList.add(state.sortDir === "asc" ? "sorted-asc" : "sorted-desc");
      }
    });
  }

  function renderMeta(payload) {
    const open = Boolean(payload.market_open);
    els.marketStatus.textContent = open ? "连续竞价中" : "已收盘 / 非交易时段";
    els.marketStatus.className = `value ${open ? "open" : "closed"}`;
    els.updatedAt.textContent = formatDateTime(payload.updated_at);
    els.nextRefreshAt.textContent = formatDateTime(payload.next_refresh_at);
    els.staleRow.classList.toggle("hidden", !payload.stale);
  }

  async function loadData() {
    try {
      const response = await fetch("/api/qdii-etf/premiums");
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }
      const payload = await response.json();
      state.items = Array.isArray(payload.items) ? payload.items : [];
      renderMeta(payload);
      renderTable();
    } catch (err) {
      els.tableBody.innerHTML = `<tr><td colspan="8" class="empty">加载失败：${err.message}</td></tr>`;
    }
  }

  els.searchInput.addEventListener("input", (event) => {
    state.query = event.target.value || "";
    renderTable();
  });

  els.headers.forEach((th) => {
    th.addEventListener("click", () => {
      const key = th.dataset.key;
      if (state.sortKey === key) {
        state.sortDir = state.sortDir === "asc" ? "desc" : "asc";
      } else {
        state.sortKey = key;
        state.sortDir = key === "premium_percent" ? "desc" : "asc";
      }
      syncSortHeaders();
      renderTable();
    });
  });

  function parseWatchlistInput(raw) {
    return String(raw || "")
      .split(/[\s,;，；]+/)
      .map((x) => x.trim())
      .filter(Boolean);
  }

  async function loadWatchlist() {
    try {
      const response = await fetch("/api/watchlist");
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }
      const payload = await response.json();
      const codes = Array.isArray(payload.codes) ? payload.codes : [];
      els.watchlistInput.value = codes.join(" ");
      els.watchlistStatus.textContent = codes.length
        ? `已配置 ${codes.length} 只自选`
        : "未配置自选（将通知全部达标标的）";
    } catch (err) {
      els.watchlistStatus.textContent = `读取自选失败：${err.message}`;
    }
  }

  async function saveWatchlist() {
    const codes = parseWatchlistInput(els.watchlistInput.value);
    els.watchlistSaveBtn.disabled = true;
    els.watchlistStatus.textContent = "保存中…";
    try {
      const response = await fetch("/api/watchlist", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ codes }),
      });
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }
      const payload = await response.json();
      const saved = Array.isArray(payload.codes) ? payload.codes : [];
      els.watchlistInput.value = saved.join(" ");
      els.watchlistStatus.textContent = saved.length
        ? `已保存 ${saved.length} 只自选`
        : "已清空自选（将通知全部达标标的）";
    } catch (err) {
      els.watchlistStatus.textContent = `保存失败：${err.message}`;
    } finally {
      els.watchlistSaveBtn.disabled = false;
    }
  }

  els.watchlistSaveBtn.addEventListener("click", saveWatchlist);

  syncSortHeaders();
  loadData();
  loadWatchlist();
  setInterval(loadData, 60_000);
})();
