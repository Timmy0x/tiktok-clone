/* Loop feed: snap-scrolling player, infinite paging, likes, comments. */
(() => {
  "use strict";

  const feed = document.getElementById("feed");
  if (!feed) return;

  const sentinel = document.getElementById("sentinel");
  const template = document.getElementById("card-template");
  const drawer = document.getElementById("drawer");
  const scrim = document.getElementById("scrim");
  const commentList = document.getElementById("comment-list");
  const commentForm = document.getElementById("comment-form");
  const drawerCount = document.getElementById("drawer-count");

  const state = {
    mode: feed.dataset.mode || "foryou",
    offset: Number(feed.dataset.offset || 0),
    loading: false,
    done: false,
    muted: true,
    activeId: null,
    drawerVideoId: null,
    counted: new Set(),
  };

  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------- helpers ---------- */

  const fmt = (n) => {
    n = Number(n) || 0;
    if (n < 1000) return String(n);
    if (n < 1e6) return (n / 1000).toFixed(n < 1e4 ? 1 : 0).replace(/\.0$/, "") + "K";
    return (n / 1e6).toFixed(1).replace(/\.0$/, "") + "M";
  };

  async function api(url, options = {}) {
    const res = await fetch(url, {
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": window.CSRF_TOKEN || "" },
      ...options,
    });
    let body = null;
    try { body = await res.json(); } catch { /* empty body */ }
    if (!res.ok) {
      const err = new Error((body && body.error) || `Request failed (${res.status})`);
      err.status = res.status;
      throw err;
    }
    return body;
  }

  /* ---------- card wiring ---------- */

  function hydrate(card) {
    const video = card.querySelector(".card-video");
    if (video && !video.src && card.dataset.src) {
      video.src = card.dataset.src;
      video.muted = state.muted;
    }
    const bar = card.querySelector(".progress i");
    if (video && bar && !video.dataset.wired) {
      video.dataset.wired = "1";
      video.addEventListener("timeupdate", () => {
        if (!video.duration) return;
        bar.style.width = `${(video.currentTime / video.duration) * 100}%`;
      });
      video.addEventListener("ended", () => {
        video.currentTime = 0;
        video.play().catch(() => {});
      });
    }
  }

  function play(card) {
    hydrate(card);
    const video = card.querySelector(".card-video");
    if (!video) return;
    video.play().catch(() => { /* autoplay blocked until a gesture */ });

    const id = card.dataset.id;
    state.activeId = id;
    if (!state.counted.has(id)) {
      state.counted.add(id);
      api(`/api/videos/${id}/view`, { method: "POST" }).catch(() => {});
    }
  }

  function pause(card) {
    const video = card.querySelector(".card-video");
    if (video) video.pause();
  }

  const player = new IntersectionObserver((entries) => {
    for (const entry of entries) {
      const card = entry.target;
      if (entry.isIntersecting && entry.intersectionRatio > 0.6) play(card);
      else pause(card);
    }
  }, { root: feed, threshold: [0, 0.6, 1] });

  function register(card) {
    hydrate(card);
    player.observe(card);
  }

  feed.querySelectorAll(".card").forEach(register);

  /* ---------- paging ---------- */

  async function loadMore() {
    if (state.loading || state.done) return;
    state.loading = true;
    showSkeleton(true);
    try {
      const data = await api(
        `/api/feed?mode=${encodeURIComponent(state.mode)}&offset=${state.offset}&limit=8`
      );
      const frag = document.createDocumentFragment();
      for (const v of data.videos) {
        const node = template.content.firstElementChild.cloneNode(true);
        node.dataset.id = v.id;
        node.dataset.src = v.url;
        node.dataset.liked = String(v.liked);
        node.dataset.following = String(v.following);

        const video = node.querySelector(".card-video");
        if (v.thumb) video.poster = v.thumb;
        video.setAttribute("aria-label", `Video by ${v.author.username}`);

        node.querySelector(".author").textContent = `@${v.author.username}`;
        node.querySelector(".author").href = `/@${v.author.username}`;

        const caption = node.querySelector(".caption");
        if (v.caption) caption.textContent = v.caption;
        else if (caption) caption.remove();

        node.querySelector(".meta").textContent =
          `${fmt(v.views)} views${v.source === "rss3" ? " · via RSS3" : ""}`;

        const like = node.querySelector(".act-like");
        like.classList.toggle("on", v.liked);
        like.setAttribute("aria-pressed", String(v.liked));
        like.querySelector(".count").textContent = fmt(v.likes);
        node.querySelector('[data-act="comment"] .count').textContent = fmt(v.comments);

        frag.appendChild(node);
      }
      feed.insertBefore(frag, sentinel);
      feed.querySelectorAll(".card:not([data-registered])").forEach((card) => {
        card.dataset.registered = "1";
        register(card);
      });

      state.offset = data.offset;
      if (!data.has_more || !data.videos.length) state.done = true;
    } catch {
      state.done = true;
    } finally {
      state.loading = false;
      showSkeleton(false);
    }
  }

  /* Prefetch the next page when the last card comes into view, and keep a
     skeleton card in the list while it loads so the snap doesn't jump. */
  const skeleton = document.createElement("div");
  skeleton.className = "card card-skeleton";
  skeleton.setAttribute("aria-hidden", "true");
  skeleton.innerHTML = '<div class="skeleton-block"></div>';

  function showSkeleton(on) {
    if (on) feed.insertBefore(skeleton, sentinel);
    else skeleton.remove();
  }

  if (sentinel && "IntersectionObserver" in window) {
    new IntersectionObserver((entries) => {
      if (entries.some((e) => e.isIntersecting)) loadMore();
    }, { root: feed, rootMargin: "600px" }).observe(sentinel);
  }

  /* also trigger when the second-to-last card is active, so the next page
     is usually ready before the user reaches the end */
  feed.addEventListener("scroll", () => {
    if (state.loading || state.done) return;
    const cards = feed.querySelectorAll(".card:not(.card-skeleton)");
    if (cards.length && cards[cards.length - 1].dataset.id === state.activeId) loadMore();
  }, { passive: true });

  /* ---------- actions ---------- */

  async function toggleLike(card, button) {
    const id = card.dataset.id;
    button.disabled = true;
    try {
      const data = await api(`/api/videos/${id}/like`, { method: "POST" });
      button.classList.toggle("on", data.liked);
      button.setAttribute("aria-pressed", String(data.liked));
      button.querySelector(".count").textContent = fmt(data.likes);
      card.dataset.liked = String(data.liked);
    } catch (err) {
      if (err.status === 401) {
        window.location.href = "/login";
        return;
      }
      flash(err.message);
    } finally {
      button.disabled = false;
    }
  }

  function flash(message) {
    let box = document.querySelector(".toast");
    if (!box) {
      box = document.createElement("div");
      box.className = "toast";
      box.style.cssText =
        "position:fixed;left:50%;bottom:96px;transform:translateX(-50%);z-index:80;" +
        "padding:10px 16px;border-radius:999px;background:#1c1c26;border:1px solid #26262f;" +
        "font-size:.85rem;pointer-events:none;transition:opacity .2s ease";
      document.body.appendChild(box);
    }
    box.textContent = message;
    box.style.opacity = "1";
    clearTimeout(box._t);
    box._t = setTimeout(() => { box.style.opacity = "0"; }, 2200);
  }

  async function share(card) {
    const id = card.dataset.id;
    const url = `${window.location.origin}/v/${id}`;
    const caption = card.querySelector(".caption")?.textContent || "Check this out";
    if (navigator.share) {
      try {
        await navigator.share({ title: "Loop", text: caption, url });
        return;
      } catch { /* user cancelled */ }
    }
    try {
      await navigator.clipboard.writeText(url);
      flash("Link copied");
    } catch {
      flash(url);
    }
  }

  function toggleMute() {
    state.muted = !state.muted;
    feed.querySelectorAll(".card-video").forEach((v) => { v.muted = state.muted; });
    feed.querySelectorAll("[data-mute-glyph]").forEach((g) => {
      g.textContent = state.muted ? "🔇" : "🔊";
    });
  }

  /* ---------- comments ---------- */

  function renderComments(comments) {
    commentList.replaceChildren();
    if (!comments.length) {
      const li = document.createElement("li");
      li.className = "body";
      li.style.color = "var(--ink-faint)";
      li.textContent = "No comments yet. Start it off.";
      commentList.appendChild(li);
      return;
    }
    for (const c of comments) {
      const li = document.createElement("li");
      const who = document.createElement("span");
      who.className = "who";
      who.textContent = `@${c.username}`;
      const body = document.createElement("span");
      body.className = "body";
      body.textContent = c.body;
      li.append(who, body);
      commentList.appendChild(li);
    }
  }

  async function openComments(card) {
    const id = card.dataset.id;
    state.drawerVideoId = id;
    drawer.hidden = false;
    scrim.hidden = false;
    commentList.replaceChildren();
    drawerCount.textContent = "…";
    try {
      const data = await api(`/api/videos/${id}/comments`);
      drawerCount.textContent = String(data.comments.length);
      renderComments(data.comments);
    } catch {
      drawerCount.textContent = "0";
      renderComments([]);
    }
  }

  function closeComments() {
    drawer.hidden = true;
    scrim.hidden = true;
    state.drawerVideoId = null;
    commentForm.reset();
  }

  commentForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const input = commentForm.querySelector("input[name=body]");
    const body = input.value.trim();
    if (!body || !state.drawerVideoId) return;

    const submit = commentForm.querySelector("button");
    submit.disabled = true;
    try {
      const data = await api(`/api/videos/${state.drawerVideoId}/comments`, {
        method: "POST",
        body: JSON.stringify({ body }),
      });
      input.value = "";
      const current = [...commentList.querySelectorAll("li")];
      const existing = current.length === 1 && current[0].textContent.includes("No comments yet") ? [] : current;
      const li = document.createElement("li");
      const who = document.createElement("span");
      who.className = "who";
      who.textContent = `@${data.comment.username}`;
      const text = document.createElement("span");
      text.className = "body";
      text.textContent = data.comment.body;
      li.append(who, text);
      if (!existing.length) commentList.replaceChildren(li);
      else commentList.prepend(li);
      drawerCount.textContent = String(data.comments);

      const card = feed.querySelector(`.card[data-id="${state.drawerVideoId}"]`);
      const count = card?.querySelector('[data-act="comment"] .count');
      if (count) count.textContent = fmt(data.comments);
    } catch (err) {
      if (err.status === 401) {
        window.location.href = "/login";
        return;
      }
      flash(err.message);
    } finally {
      submit.disabled = false;
    }
  });

  document.querySelectorAll("[data-close-drawer]").forEach((el) => {
    el.addEventListener("click", closeComments);
  });

  /* ---------- delegation ---------- */

  feed.addEventListener("click", (event) => {
    const button = event.target.closest("[data-act]");
    if (!button) return;
    const card = button.closest(".card");
    if (!card) return;

    switch (button.dataset.act) {
      case "like": toggleLike(card, button); break;
      case "comment": openComments(card); break;
      case "share": share(card); break;
      case "mute": toggleMute(); break;
    }
  });

  /* tap the video to pause / resume */
  feed.addEventListener("click", (event) => {
    if (event.target.closest("[data-act]")) return;
    const video = event.target.closest(".card-video");
    if (!video) return;
    if (video.paused) video.play().catch(() => {});
    else video.pause();
  });

  /* ---------- keyboard ---------- */

  document.addEventListener("keydown", (event) => {
    if (event.target.matches("input, textarea")) return;
    if (event.key === "Escape" && !drawer.hidden) { closeComments(); return; }

    const cards = [...feed.querySelectorAll(".card")];
    if (!cards.length) return;
    const index = cards.findIndex((c) => c.dataset.id === state.activeId);

    if (event.key === "ArrowDown" || event.key === "j") {
      const next = cards[Math.min(index + 1, cards.length - 1)];
      next?.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth" });
      event.preventDefault();
    } else if (event.key === "ArrowUp" || event.key === "k") {
      const prev = cards[Math.max(index - 1, 0)];
      prev?.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth" });
      event.preventDefault();
    } else if (event.key === "m") {
      toggleMute();
    }
  });

  /* pause everything when the tab is hidden */
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) feed.querySelectorAll(".card-video").forEach((v) => v.pause());
    else {
      const card = feed.querySelector(`.card[data-id="${state.activeId}"]`);
      if (card) play(card);
    }
  });
})();
