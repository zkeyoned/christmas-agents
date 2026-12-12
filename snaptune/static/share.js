(function () {
  "use strict";

  var toastEl = document.getElementById("toast");
  var toastTimer = null;
  function toast(text) {
    if (!toastEl) return;
    toastEl.textContent = text;
    toastEl.classList.add("on");
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(function () { toastEl.classList.remove("on"); }, 2200);
  }

  function legacyCopy(text) {
    return new Promise(function (resolve, reject) {
      var area = document.createElement("textarea");
      area.value = text;
      area.setAttribute("readonly", "");
      area.style.position = "fixed";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      var ok = false;
      try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
      document.body.removeChild(area);
      ok ? resolve() : reject(new Error("copy failed"));
    });
  }

  function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) {
      return navigator.clipboard.writeText(text).catch(function () { return legacyCopy(text); });
    }
    return legacyCopy(text);
  }

  // 先把海报取回来放着：点 Share 时必须在同一次点击里调用分享，来不及现取
  function prefetch(url, name) {
    var box = { file: null };
    if (!window.fetch || !window.File) return box;
    fetch(url)
      .then(function (res) { return res.ok ? res.blob() : null; })
      .then(function (blob) { if (blob) box.file = new File([blob], name, { type: "image/png" }); })
      .catch(function () {});
    return box;
  }

  function shareWith(box, data, fallbackText) {
    var withFile = box.file && navigator.canShare && navigator.canShare({ files: [box.file] });
    if (withFile) {
      return navigator.share({ files: [box.file], title: data.title, text: data.text })
        .catch(function (err) { if (err && err.name !== "AbortError") toast("Couldn't open the share sheet"); });
    }
    if (navigator.share) {
      return navigator.share(data).catch(function () {});
    }
    return copyText(fallbackText).then(function () { toast("Link copied"); }, function () { toast("Copy this page's address to share it"); });
  }

  function post(url, fields) {
    var body = new FormData();
    Object.keys(fields || {}).forEach(function (key) { body.append(key, fields[key]); });
    return fetch(url, { method: "POST", body: body, credentials: "same-origin" }).then(function (res) {
      return res.json().then(function (data) {
        if (!res.ok) throw new Error(data.error || "Something went wrong.");
        return data;
      });
    });
  }

  /* ---------- moment page ---------- */
  var moment = document.querySelector(".moment[data-id]");
  if (moment) {
    var id = moment.dataset.id;
    var pageUrl = moment.dataset.url;
    var title = moment.dataset.title;
    var fmt = "story";
    var boxes = { story: prefetch("/m/" + id + "/poster.png?fmt=story", "snaptune-" + id + ".png"), square: null };

    var save = document.getElementById("save");
    var img = document.getElementById("poster-img");
    var link = document.getElementById("poster-link");

    document.querySelectorAll(".seg button").forEach(function (button) {
      button.addEventListener("click", function () {
        fmt = button.dataset.fmt;
        document.querySelectorAll(".seg button").forEach(function (b) { b.setAttribute("aria-pressed", String(b === button)); });
        var src = "/m/" + id + "/poster.png?fmt=" + fmt;
        save.href = src + "&dl=1";
        if (img.getAttribute("src") !== src) link.classList.add("is-loading");
        img.src = src;
        link.href = src;
        link.classList.toggle("is-square", fmt === "square");
        if (!boxes[fmt]) boxes[fmt] = prefetch(src, "snaptune-" + id + "-" + fmt + ".png");
      });
    });

    document.getElementById("share").addEventListener("click", function () {
      shareWith(boxes[fmt] || boxes.story, { title: title, text: title + " " + pageUrl, url: pageUrl }, pageUrl);
    });
    document.getElementById("copy").addEventListener("click", function () {
      copyText(pageUrl).then(function () { toast("Link copied"); }, function () { toast("Couldn't copy. Use the address bar."); });
    });
    save.addEventListener("click", function () { toast("Poster saved"); });

    document.querySelectorAll(".use").forEach(function (button) {
      button.addEventListener("click", function () {
        button.disabled = true;
        post("/api/moment/" + id + "/use", { index: button.dataset.index })
          .then(function () { window.location.reload(); })
          .catch(function (err) { button.disabled = false; toast(err.message); });
      });
    });

    var another = document.getElementById("another");
    if (another) {
      another.addEventListener("click", function () {
        another.disabled = true;
        another.textContent = "Finding another…";
        post("/api/moment/" + id + "/another")
          .then(function (data) { window.location.href = data.manage_url || "/m/" + data.id; })
          .catch(function (err) { another.disabled = false; another.textContent = "Try another song"; toast(err.message); });
      });
    }
  }

  /* ---------- recap page ---------- */
  var recap = document.getElementById("recap-share");
  if (recap) {
    var box = prefetch(recap.dataset.poster, "snaptune-recap.png");
    var home = window.location.origin + "/";
    document.getElementById("recap-share-btn").addEventListener("click", function () {
      if (box.file && navigator.canShare && navigator.canShare({ files: [box.file] })) {
        navigator.share({ files: [box.file], title: "My Snaptune soundtrack", text: "My soundtrack, one photo at a time. " + home })
          .catch(function () {});
      } else {
        toast("Save the poster, then post it anywhere");
      }
    });
    document.getElementById("recap-save").addEventListener("click", function () { toast("Poster saved"); });
  }
})();
