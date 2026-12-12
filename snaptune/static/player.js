(function () {
  "use strict";

  var audio = new Audio();
  audio.preload = "none";

  var state = { button: null, bar: null };
  var pending = null;

  function cardOf(button) {
    return button.closest(".player") || button.closest(".cell") || button.closest(".row");
  }

  function paint(flag) {
    var card = state.button ? cardOf(state.button) : null;
    if (card) card.classList.toggle("playing", flag);
  }

  function reset() {
    paint(false);
    if (state.bar) state.bar.style.width = "0%";
  }

  function toggle(button, src, bar) {
    if (!src) return;
    if (state.button === button && !audio.paused) {
      audio.pause();
      return;
    }
    if (state.button !== button) {
      reset();
      state.button = button;
      state.bar = bar || null;
    }
    if (audio.src !== src) {
      audio.src = src;
      pending = true;
    }
    audio.play().catch(function () {
      pending = false;
      paint(false);
    });
  }

  audio.addEventListener("playing", function () {
    pending = false;
    paint(true);
  });

  audio.addEventListener("pause", function () {
    if (!pending) paint(false);
  });

  audio.addEventListener("ended", function () {
    audio.currentTime = 0;
    reset();
  });

  audio.addEventListener("timeupdate", function () {
    if (!state.bar) return;
    var pct = audio.duration ? (audio.currentTime / audio.duration) * 100 : 0;
    state.bar.style.width = Math.min(100, pct) + "%";
  });

  document.querySelectorAll(".player").forEach(function (player) {
    var button = player.querySelector(".play");
    if (!button) return;
    button.addEventListener("click", function () {
      toggle(button, player.dataset.preview, player.querySelector(".progress span"));
    });
  });

  document.querySelectorAll(".cell, .row").forEach(function (cell) {
    var button = cell.querySelector(".mini-play");
    if (!button) return;
    button.addEventListener("click", function (event) {
      event.preventDefault();
      event.stopPropagation();
      toggle(button, cell.dataset.preview, null);
    });

    var timer = null;
    cell.addEventListener(
      "touchstart",
      function () {
        timer = window.setTimeout(function () {
          cell.classList.add("show-play");
        }, 320);
      },
      { passive: true }
    );
    ["touchend", "touchmove", "touchcancel"].forEach(function (name) {
      cell.addEventListener(name, function () {
        window.clearTimeout(timer);
      }, { passive: true });
    });
  });

  document.addEventListener(
    "touchstart",
    function (event) {
      if (!event.target.closest || !event.target.closest(".cell")) {
        document.querySelectorAll(".cell.show-play").forEach(function (cell) {
          cell.classList.remove("show-play");
        });
      }
    },
    { passive: true }
  );
})();
