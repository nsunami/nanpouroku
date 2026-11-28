(() => {
  const root = document.querySelector("[data-search]");
  if (!root) return;

  const indexUrl = root.dataset.index;
  const input = document.getElementById("search-input");
  const volumeFilter = document.getElementById("volume-filter");
  const layerFilter = document.getElementById("layer-filter");
  const proofreadOnly = document.getElementById("proofread-only");
  const statusEl = document.getElementById("search-status");
  const resultsEl = document.getElementById("search-results");

  let pages = [];
  let timer = null;

  function normalize(value) {
    return value
      .normalize("NFKC")
      .replace(/[ァ-ヶ]/g, (char) =>
        String.fromCharCode(char.charCodeAt(0) - 0x60)
      )
      .replace(/[、。．，・「」『』【】（）()［］\[\]｛｝{}〈〉《》〔〕\s]/g, "")
      .toLowerCase();
  }

  function escapeHtml(value) {
    return value.replace(/[&<>"']/g, (char) => {
      switch (char) {
        case "&": return "&amp;";
        case "<": return "&lt;";
        case ">": return "&gt;";
        case '"': return "&quot;";
        default: return "&#39;";
      }
    });
  }

  function escapeRegExp(value) {
    return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  }

  function highlight(text, query) {
    const escaped = escapeHtml(text);
    if (!query) return escaped;
    const pattern = new RegExp(escapeRegExp(escapeHtml(query)), "gi");
    return escaped.replace(pattern, (match) => `<mark>${match}</mark>`);
  }

  function makeSnippet(text, normalizedQuery) {
    const normalized = normalize(text);
    const index = normalized.indexOf(normalizedQuery);
    if (index < 0) return text.slice(0, 160);

    const estimated = Math.floor((index / Math.max(1, normalized.length)) * text.length);
    const start = Math.max(0, estimated - 45);
    const end = Math.min(text.length, start + 190);
    return `${start > 0 ? "…" : ""}${text.slice(start, end)}${end < text.length ? "…" : ""}`;
  }

  function countMatches(text, normalizedQuery) {
    if (!normalizedQuery) return 0;
    const normalized = normalize(text);
    let count = 0;
    let position = normalized.indexOf(normalizedQuery);
    while (position !== -1 && count < 99) {
      count += 1;
      position = normalized.indexOf(normalizedQuery, position + normalizedQuery.length);
    }
    return count;
  }

  function render(results, query) {
    if (!query) {
      resultsEl.innerHTML = "";
      statusEl.textContent = "検索語を入力してください。";
      return;
    }

    if (results.length === 0) {
      resultsEl.innerHTML = "";
      statusEl.textContent = "見つかりませんでした。旧字体・変体仮名の表記ゆれにより、別の表記もお試しください。";
      return;
    }

    statusEl.textContent = `${results.length}ページで見つかりました。`;
    resultsEl.innerHTML = results
      .map(({ page, count }) => {
        const snippet = makeSnippet(page.text, normalize(query));
        const isTranslation = page.layer === "translation";
        const layerLabel = isTranslation ? "現代語訳" : "原文";
        const layerClass = isTranslation
          ? "result__layer--translation"
          : "result__layer--original";
        const confidence =
          page.confidence == null
            ? ""
            : ` · 平均信頼度 ${Number(page.confidence).toFixed(2)}`;
        return `
          <article class="result">
            <h2><a href="${page.url}">${escapeHtml(page.label)}</a></h2>
            <p class="result__meta">
              <span class="result__layer ${layerClass}">${layerLabel}</span>
              ${escapeHtml(page.status_label)}${confidence} · ${count}箇所
            </p>
            <p class="result__snippet">${highlight(snippet, query)}</p>
          </article>`;
      })
      .join("");
  }

  function search() {
    const query = input.value.trim();
    const normalizedQuery = normalize(query);
    const volume = volumeFilter.value;
    const layer = layerFilter.value;
    const onlyProofread = proofreadOnly.checked;

    if (!normalizedQuery) {
      render([], "");
      return;
    }

    const results = [];
    for (const page of pages) {
      if (volume && page.volume !== volume) continue;
      if (layer && page.layer !== layer) continue;
      if (onlyProofread) {
        const verified =
          page.layer === "translation"
            ? page.status === "reviewed"
            : page.status === "proofread";
        if (!verified) continue;
      }
      const count = countMatches(page.text, normalizedQuery);
      if (count > 0) results.push({ page, count });
    }

    results.sort((a, b) => {
      if (b.count !== a.count) return b.count - a.count;
      return a.page.label.localeCompare(b.page.label, "ja");
    });

    render(results.slice(0, 60), query);

    const url = new URL(location.href);
    if (query) url.searchParams.set("q", query);
    else url.searchParams.delete("q");
    history.replaceState(null, "", url);
  }

  function scheduleSearch() {
    clearTimeout(timer);
    timer = setTimeout(search, 140);
  }

  function buildVolumeFilter() {
    const seen = new Map();
    for (const page of pages) {
      if (!seen.has(page.volume)) {
        seen.set(page.volume, page.volume_label);
      }
    }
    for (const [value, label] of seen) {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = label;
      volumeFilter.appendChild(option);
    }
  }

  fetch(indexUrl, { cache: "no-cache" })
    .then((response) => {
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      return response.json();
    })
    .then((data) => {
      pages = data.pages || [];
      buildVolumeFilter();

      const params = new URLSearchParams(location.search);
      const initial = params.get("q");
      if (initial) {
        input.value = initial;
        search();
      } else {
        statusEl.textContent = "検索語を入力してください。";
      }
    })
    .catch((error) => {
      console.error(error);
      statusEl.textContent = "検索索引を読み込めませんでした。";
    });

  input.addEventListener("input", scheduleSearch);
  volumeFilter.addEventListener("change", scheduleSearch);
  layerFilter.addEventListener("change", scheduleSearch);
  proofreadOnly.addEventListener("change", scheduleSearch);
  input.form.addEventListener("submit", (event) => {
    event.preventDefault();
    search();
  });
})();
