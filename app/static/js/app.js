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
