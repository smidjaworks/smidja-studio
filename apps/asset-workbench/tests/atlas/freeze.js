// The page as it is drawn now, frozen into markup a design canvas can hold (tests/atlas/README.md).
// Runs in the page; answers {html, images, rootStyle, bodyClass, theme, problems}.
//
// A copy of <body> is taken and fixed up from the live elements beside it, since what a person
// sees is more than the markup: a canvas's pixels, a video's frame, what is typed in a field, a
// checkbox ticked. Every picture is named by a token, `atlas-img:<n>`, and its URL listed, so the
// capture saves the bytes beside the markup and the canvas's generator points it at an upload.
async () => {
  const problems = [];
  const urls = [];
  const token = (url) => {
    const at = urls.indexOf(url);
    if (at >= 0) return `atlas-img:${at}`;
    urls.push(url);
    return `atlas-img:${urls.length - 1}`;
  };
  const pairs = (selector, live, copy) => {
    const a = live.querySelectorAll(selector);
    const b = copy.querySelectorAll(selector);
    return Array.from(a, (element, n) => [element, b[n]]);
  };
  const snapshot = (draw, width, height) => {
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    draw(canvas.getContext("2d"));
    return canvas.toDataURL("image/png");
  };
  const asImage = (live, copy, src) => {
    const img = document.createElement("img");
    for (const { name, value } of copy.attributes) img.setAttribute(name, value);
    const box = live.getBoundingClientRect();
    if (!copy.getAttribute("style")?.includes("width")) {
      img.style.width = `${box.width}px`;
      img.style.height = `${box.height}px`;
    }
    img.setAttribute("alt", "");
    img.setAttribute("src", token(src));
    copy.replaceWith(img);
  };

  const body = document.body;
  const copy = body.cloneNode(true);

  // Pixels first, while the copy's elements still match the live ones one for one.
  for (const [live, frozen] of pairs("canvas", body, copy)) {
    try {
      if (live.width && live.height) asImage(live, frozen, live.toDataURL("image/png"));
      else frozen.remove();
    } catch (error) {
      problems.push(`canvas ${live.className}: ${error}`);
    }
  }
  for (const [live, frozen] of pairs("video", body, copy)) {
    try {
      const w = live.videoWidth || live.clientWidth || 1;
      const h = live.videoHeight || live.clientHeight || 1;
      asImage(live, frozen, snapshot((ctx) => ctx.drawImage(live, 0, 0, w, h), w, h));
    } catch (error) {
      problems.push(`video: ${error}`);
    }
  }

  // What a person typed or chose lives in properties, not attributes.
  for (const [live, frozen] of pairs("input", body, copy)) {
    if (live.type === "checkbox" || live.type === "radio") {
      if (live.checked) frozen.setAttribute("checked", "");
      else frozen.removeAttribute("checked");
    } else if (live.type !== "file" && live.type !== "password") {
      frozen.setAttribute("value", live.value);
    }
  }
  for (const [live, frozen] of pairs("textarea", body, copy)) frozen.textContent = live.value;
  for (const [live, frozen] of pairs("select", body, copy)) {
    frozen.querySelectorAll("option").forEach((option, n) => {
      if (n === live.selectedIndex) option.setAttribute("selected", "");
      else option.removeAttribute("selected");
    });
  }
  // Pictures: <img>, and url(...) in an inline style.
  // A blob: URL lives only in this page: its bytes come along as a data: URL.
  const asData = async (url) => {
    if (!url.startsWith("blob:")) return url;
    const blob = await (await fetch(url)).blob();
    return await new Promise((done) => {
      const reader = new FileReader();
      reader.onload = () => done(reader.result);
      reader.readAsDataURL(blob);
    });
  };
  const named = async (url) => (url.startsWith("atlas-img:") ? url : token(await asData(new URL(url, location.href).href)));
  for (const img of copy.querySelectorAll("img")) {
    const src = img.getAttribute("src");
    img.removeAttribute("srcset");
    img.removeAttribute("loading");
    if (src) img.setAttribute("src", await named(src));
  }
  for (const element of copy.querySelectorAll("[style*='url(']")) {
    let style = element.getAttribute("style");
    for (const [whole, , url] of style.matchAll(/url\((['"]?)([^'")]+)\1\)/g)) {
      style = style.replace(whole, `url("${await named(url)}")`);
    }
    element.setAttribute("style", style);
  }

  // What only runs, or only points elsewhere.
  copy.querySelectorAll("script, noscript, template, link, iframe, object, embed").forEach((e) => e.remove());
  for (const element of copy.querySelectorAll("*")) {
    for (const { name } of Array.from(element.attributes)) {
      if (name.startsWith("on")) element.removeAttribute(name);
    }
  }

  return {
    html: copy.innerHTML,
    images: urls,
    rootStyle: document.documentElement.getAttribute("style") || "",
    bodyClass: body.className || "",
    theme: document.documentElement.dataset.theme || "dusk",
    problems,
  };
};
