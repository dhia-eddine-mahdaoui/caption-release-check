import { theme } from "./product.js";
export { theme };
export const title = "Compare cuts",
  table = title,
  start = title,
  columns = ["Item", "Result", "Evidence"];
export const intro =
  "Load a recut JSON file or edit the example below. Each run retains its own input and review history.";
export function fields(root, data, change, { el, fail }) {
  const media = el(el(root, "label", "Revised video (optional)"), "input");
  media.id = "media";
  media.type = "file";
  media.accept = "video/mp4,video/webm";
  const label = el(root, "label", "Compare cuts · JSON");
  const f = el(label, "input");
  f.type = "file";
  f.accept = ".json";
  f.onchange = async () => {
    try {
      const value = JSON.parse(await f.files[0].text());
      data.recut =
        Object.keys(value).length === 1 && value.recut ? value.recut : value;
      change();
    } catch (e) {
      fail(e);
    }
  };
}
export function metrics(root, j, { el }) {
  for (const [k, v] of Object.entries(j.result.metrics)) {
    const box = el(root, "div");
    el(box, "small", k);
    el(box, "strong", v);
  }
}
export function cells(tr, r, { el, status }) {
  el(tr, "td", r.subject);
  status(tr, r);
  el(tr, "td", r.evidence);
}
export function detail(root, r, j, { el }) {
  el(root, "small", r.subject);
  el(root, "h2", r.finding);
  el(root, "p", r.evidence);
}
export function stage(root, j, { link, el }) {
  if (j.state === "approved")
    link(
      root,
      "Download approved WebVTT tracks",
      "/api/recut/" + j.id + "/release",
    );
  else
    el(
      root,
      "p",
      "Accept each flagged cue with its final translation. Accepted notes become subtitle text. Hold notes remain internal.",
    );
}
export function inspect(root, r, j, { el }) {
  if (j.result.video) {
    let vid = el(root, "video");
    vid.controls = true;
    vid.width = 280;
    vid.src = "/api/jobs/" + j.id + "/media#t=" + r.start + "," + r.end;
  }
  el(root, "h3", "Original dialogue");
  el(root, "p", r.previous || "New cue");
  el(root, "h3", "Previous translation");
  el(root, "p", r.suggestion || "No unique match");
  el(root, "small", r.start + " – " + r.end + " s");
}
