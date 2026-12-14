import { file, input } from "./inputs.js";
export function fields(root, d, change) {
  let m = input(root, "Media · up to 250 MB", "file", "", () => {});
  m.id = "media";
  m.onchange = () => {
    delete d.source;
    delete d.target;
    d.anchors = [];
    change();
  };
  file(root, "Source · SRT or WebVTT", d, "source", change);
  file(root, "Translation · SRT or WebVTT", d, "target", change);
  input(root, "Spoken language", "text", d.language || "en", (v) => {
    d.language = v;
    change();
  });
  input(
    root,
    "Translation language · optional",
    "text",
    d.translation || "",
    (v) => {
      d.translation = v;
      change();
    },
  );
  input(root, "Target shift in ms", "number", 0, (v) => {
    d.anchors = [[0, v / 1000]];
    change();
  });
  input(root, "Compute rate per hour", "number", d.rate_per_hour || 0, (v) => {
    d.rate_per_hour = v;
    change();
  });
  let diar = input(
    root,
    "Local speaker labels · optional model",
    "checkbox",
    "",
    () => {
      d.diarize = diar.checked;
      change();
    },
  );
  diar.checked = !!d.diarize;
  let opt = input(
    root,
    "Compare dialogue in same language",
    "checkbox",
    "",
    () => {
      d.same_language = opt.checked;
      change();
    },
  );
  opt.checked = d.same_language !== false;
}

export const theme = "media",
  title = "Subtitle editor",
  table = "Cue list",
  columns = ["Start", "Check", "Dialogue"],
  start = "Import media",
  intro =
    "Choose audio or video for local transcription, or import two subtitle tracks. Select the media first to clear the example tracks.";
export const meta = {
  icon: "M3 14v4M8 8v16M14 3v26M20 10v12M26 6v20M31 14v4",
  create: "Import media",
  edit: "Track settings",
  search: "Find dialogue",
};
let controller;
const clock = (t) => new Date(t * 1000).toISOString().slice(11, 23);
export function metrics(root, j, { el }) {
  for (let [label, v] of Object.entries(j.result.metrics)) {
    let box = el(root, "span");
    el(box, "small", label);
    el(box, "b", v);
  }
}
export function cells(tr, r, { el, status }) {
  el(tr, "td", r.subject);
  status(tr, r);
  el(tr, "td", r.evidence);
}
export function focus(r) {
  if (r && controller) controller(r.start);
}
export function stage(root, j, { el, button, jump }) {
  let r = j.result,
    end = Math.max(...[...r.source, ...r.target].map((x) => x.end)),
    video;
  let screen = el(root, "div", "", "screen");
  if (r.has_media) {
    video = el(screen, "video");
    video.src = "/api/jobs/" + j.id + "/media";
    video.controls = true;
  } else el(screen, "small", "Caption preview");
  let sub = el(screen, "div", "", "subtitle");
  let transport = el(root, "div", "", "transport"),
    now = 0,
    playing = false,
    last = 0;
  let play = button(transport, "Play", async () => {
    if (playing) {
      stop();
      return;
    }
    if (now >= end) seek(0);
    if (video) {
      await video.play();
      return;
    }
    playing = true;
    play.textContent = "Pause";
    last = performance.now();
    tick(last);
  });
  function stop() {
    playing = false;
    if (video) video.pause();
    play.textContent = "Play";
  }
  function tick(t) {
    if (!playing || !root.contains(screen)) return;
    seek(now + (t - last) / 1000);
    last = t;
    if (now >= end) stop();
    else requestAnimationFrame(tick);
  }
  let time = el(transport, "code"),
    range = el(transport, "input");
  range.type = "range";
  range.min = 0;
  range.max = end;
  range.step = 0.01;
  range.setAttribute("aria-label", "Playhead");
  el(transport, "code", clock(end));
  let rails = el(root, "div", "", "rails"),
    scale = el(rails, "div", "", "scale");
  for (let i = 0; i <= 5; i++)
    el(scale, "span", clock((i * end) / 5).slice(3, 8));
  let groups = [];
  for (let k of ["source", "target"]) {
    let lane = el(rails, "div", "", "lane " + k);
    el(lane, "small", k);
    for (let [i, c] of r[k].entries()) {
      let b = button(lane, c.text, () => {
        if (k === "target" || r.rows.some((q) => q.id === "s" + i))
          jump(k[0] + i);
        seek(c.start);
      });
      if (k === "target" && r.rows[i]?.issue) b.className = "danger";
      b.style.left = (100 * c.start) / end + "%";
      b.style.width = (100 * (c.end - c.start)) / end + "%";
      b.title = c.text;
      groups.push([b, c]);
    }
  }
  let mark = el(rails, "i", "", "mark");
  function seek(t, fromVideo = false) {
    now = Math.max(0, Math.min(t, end));
    if (video && !fromVideo) video.currentTime = now;
    mark.style.left = (100 * now) / end + "%";
    range.value = now;
    time.textContent = clock(now);
    let lines = [];
    for (let [b, c] of groups) {
      let active = c.start <= now && now < c.end;
      b.classList.toggle("live", active);
      if (active && b.parentElement.classList.contains("target"))
        lines.push(c.text);
    }
    sub.textContent = lines.join("  ");
  }
  controller = (t) => {
    stop();
    seek(t);
  };
  range.oninput = () => seek(+range.value);
  if (video) {
    video.ontimeupdate = () => seek(video.currentTime, true);
    video.onplay = () => {
      playing = true;
      play.textContent = "Pause";
    };
    video.onpause = () => {
      playing = false;
      play.textContent = "Play";
    };
  }
  seek(0);
}
export function detail(root, r, j, { el }) {
  el(
    root,
    "small",
    r.id[0] === "t" ? "Target cue " + (+r.id.slice(1) + 1) : "Source cue",
  );
  el(root, "h2", r.finding);
  if (!r.text) el(root, "p", r.evidence);
}
export function inspect(root, row, j, { el, button, save, write }) {
  if (row.speaker) el(root, "b", row.speaker);
  if (row.id.startsWith("t") && write()) {
    let times = el(root, "div", "", "times");
    let controls = ["start", "end"].map((k) => {
      let label = el(times, "label", k + " (s)");
      let field = el(label, "input");
      field.type = "number";
      field.min = 0;
      field.step = 0.001;
      field.value = row[k];
      return field;
    });
    let field = el(root, "textarea");
    field.value = row.text;
    field.setAttribute("aria-label", "Cue text");
    let speed = el(root, "p");
    function update() {
      let delta = controls[1].valueAsNumber - controls[0].valueAsNumber;
      speed.textContent =
        delta > 0
          ? delta.toFixed(2) +
            " s · " +
            (Array.from(field.value).length / delta).toFixed(1) +
            " characters/s"
          : "End must follow start";
    }
    for (let e of [...controls, field]) e.oninput = update;
    update();
    button(
      root,
      "Save revised track",
      async () => {
        let target = structuredClone(j.result.target),
          c = target[Number(row.id.slice(1))];
        c.text = field.value.trim();
        c.start = controls[0].valueAsNumber;
        c.end = controls[1].valueAsNumber;
        if (!(c.start >= 0 && c.end > c.start && c.text))
          throw Error("Enter text and a valid time range.");
        let f = j.result.has_media
          ? await (await fetch("/api/jobs/" + j.id + "/media")).blob()
          : null;
        await save(
          {
            source: j.result.source,
            target,
            same_language:
              j.source.same_language !== false && !j.source.translation,
          },
          f,
        );
      },
      "primary",
    );
  } else if (row.text) el(root, "p", row.text);
}
