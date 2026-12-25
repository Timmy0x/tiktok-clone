/* Page-level bits that aren't the feed: follow buttons, upload guard. */
(() => {
  "use strict";

  async function api(url, options = {}) {
    const res = await fetch(url, {
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": window.CSRF_TOKEN || "" },
      ...options,
    });
    let body = null;
    try { body = await res.json(); } catch { /* no body */ }
    if (!res.ok) {
      const err = new Error((body && body.error) || `Request failed (${res.status})`);
      err.status = res.status;
      throw err;
    }
    return body;
  }

  document.querySelectorAll(".follow-btn").forEach((button) => {
    button.addEventListener("click", async () => {
      const username = button.dataset.username;
      button.disabled = true;
      try {
        // the route toggles on POST and tells us the new state
        const data = await api(`/api/users/${encodeURIComponent(username)}/follow`, {
          method: "POST",
        });
        button.dataset.following = String(data.following);
        button.textContent = data.following ? "Following" : "Follow";
        button.classList.toggle("btn-ghost", data.following);
        button.classList.toggle("btn-solid", !data.following);

        const counter = document.querySelector(".stats li:nth-child(2) strong");
        if (counter && typeof data.followers === "number") {
          counter.textContent = String(data.followers);
        }
      } catch (err) {
        if (err.status === 401) {
          window.location.href = "/login";
          return;
        }
        button.textContent = "Try again";
      } finally {
        button.disabled = false;
      }
    });
  });

  /* notifications: mark one read on click, or all at once */
  const dot = document.getElementById("notif-dot");

  function setUnread(n) {
    if (!dot) return;
    dot.textContent = String(n);
    dot.hidden = n <= 0;
  }

  document.querySelectorAll(".notif[data-notif-id]").forEach((link) => {
    link.addEventListener("click", () => {
      if (!link.classList.contains("unread")) return;
      link.classList.remove("unread");
      api("/api/notifications/read", {
        method: "POST",
        body: JSON.stringify({ id: Number(link.dataset.notifId) }),
      }).then((d) => setUnread(d.unread)).catch(() => {});
    });
  });

  document.getElementById("mark-all")?.addEventListener("click", async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    try {
      const data = await api("/api/notifications/read", { method: "POST", body: "{}" });
      setUnread(data.unread);
      document.querySelectorAll(".notif.unread").forEach((el) => el.classList.remove("unread"));
      button.remove();
    } catch {
      button.disabled = false;
    }
  });

  /* stop double-submits on upload */
  const upload = document.querySelector('form[enctype="multipart/form-data"]');
  upload?.addEventListener("submit", () => {
    const button = upload.querySelector('button[type="submit"]');
    if (button) {
      button.disabled = true;
      button.textContent = "Uploading…";
    }
  });
})();
