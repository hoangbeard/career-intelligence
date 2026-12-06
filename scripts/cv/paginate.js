// Splits a rendered CV into fixed-size pages without cutting a block in half.
// Runs inside Chromium; scripts/export_cv.py loads it and calls
// CvPagination.render(options).
//
// Each child of the measure root (or of a .resume-section) is one block. A
// block that does not fit on the current page moves to the next one. Long
// plain paragraphs and lists can be split into smaller fragments (lines,
// list items) so a page is not left half empty. `\newpage` in the Markdown
// becomes a forced page break. Whether a block fits is decided by laying the
// page out off screen (collapsed margins count once), not by summing block
// heights. An entry heading never ends a page alone.
(() => {
  const outerHeight = (element) => {
    const rect = element.getBoundingClientRect();
    const style = window.getComputedStyle(element);
    return rect.height + (parseFloat(style.marginTop) || 0) + (parseFloat(style.marginBottom) || 0);
  };

  const escapeHtml = (value) =>
    value.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

  const lineHeightOf = (element) => {
    const style = window.getComputedStyle(element);
    const lineHeight = parseFloat(style.lineHeight);
    return Number.isFinite(lineHeight) ? lineHeight : (parseFloat(style.fontSize) || 16) * 1.2;
  };

  const isPlainParagraph = (element) =>
    element instanceof HTMLParagraphElement &&
    Array.from(element.childNodes).every((node) => node.nodeType === Node.TEXT_NODE);

  const isList = (element) => element instanceof HTMLUListElement || element instanceof HTMLOListElement;

  const measureParagraphText = (paragraph, text, isLast) => {
    const clone = paragraph.cloneNode(false);
    clone.classList.add("resume-paragraph-fragment");
    clone.textContent = text;
    if (!isLast) clone.style.marginBottom = "0";
    paragraph.after(clone);
    const height = outerHeight(clone);
    clone.remove();
    return height;
  };

  const splitParagraph = (paragraph, blockHeight) => {
    const text = (paragraph.textContent || "").replace(/\s+/g, " ").trim();
    if (text.length < 80) return undefined;
    const lineHeight = lineHeightOf(paragraph);
    if (blockHeight < lineHeight * 1.8) return undefined;

    const chunks = [];
    let current = "";
    for (const word of text.split(/\s+/)) {
      const next = current ? `${current} ${word}` : word;
      if (current && measureParagraphText(paragraph, next, false) > lineHeight * 1.65) {
        chunks.push(current);
        current = word;
      } else {
        current = next;
      }
    }
    if (current) chunks.push(current);
    if (chunks.length < 2) return undefined;

    return chunks.map((chunk, index) => {
      const isLast = index === chunks.length - 1;
      const margin = isLast ? "" : ' style="margin-bottom:0"';
      return {
        html: `<p class="resume-paragraph-fragment"${margin}>${escapeHtml(chunk)}</p>`,
        height: measureParagraphText(paragraph, chunk, isLast),
      };
    });
  };

  const listFragment = (list, item, index, isLast) => {
    const fragment = list.cloneNode(false);
    const computed = window.getComputedStyle(list);
    fragment.classList.add("resume-list-fragment");
    fragment.style.marginLeft = computed.marginLeft;
    fragment.style.marginTop = index === 0 ? computed.marginTop : "0px";
    fragment.style.marginBottom = isLast ? computed.marginBottom : "0px";
    if (fragment instanceof HTMLOListElement) {
      const start = list.start > 0 ? list.start : 1;
      fragment.start = start + index;
    }
    fragment.append(item.cloneNode(true));
    return fragment;
  };

  const splitList = (list) => {
    const items = Array.from(list.children).filter((child) => child instanceof HTMLLIElement);
    if (items.length < 2) return undefined;
    return items.map((item, index) => {
      const isLast = index === items.length - 1;
      const fragment = listFragment(list, item, index, isLast);
      list.after(fragment);
      const height = outerHeight(fragment);
      fragment.remove();
      return { html: fragment.outerHTML, height };
    });
  };

  // An entry heading (h2, h3) and the short title lines right after an h3
  // (role, dates) should not end a page: they move to the next page with the
  // first block of their content.
  const markKeepWithNext = (blocks) => {
    let titleLines = 0;
    for (const block of blocks) {
      const tag = block.tag;
      if (tag === "H2" || tag === "H3") {
        block.keepWithNext = true;
        titleLines = tag === "H3" ? 2 : 0;
      } else if ((tag === "P" || tag === "DL") && titleLines > 0 && !block.fragments) {
        block.keepWithNext = true;
        titleLines -= 1;
      } else {
        titleLines = 0;
      }
    }
    return blocks;
  };

  const measureBlocks = (container) =>
    markKeepWithNext(
      Array.from(container.children)
        .flatMap((child) => (child.classList.contains("resume-section") ? Array.from(child.children) : [child]))
        .map((child) => {
          const height = outerHeight(child);
          return {
            html: child.outerHTML,
            tag: child.tagName,
            height,
            keepWithNext: false,
            pageBreak: child.dataset.pageBreak === "true",
            fragments: isPlainParagraph(child) ? splitParagraph(child, height) : isList(child) ? splitList(child) : undefined,
          };
        }),
    );

  // Returns a function that lays out a list of blocks in an off-screen page and
  // gives the real content height: from the top of the content box to the
  // bottom of the last block. Unlike a sum of block heights, this counts
  // collapsed margins once and applies the sibling rules of the stylesheet.
  // The trailing margin of the last block is left out; it is never visible.
  const layoutProbe = (template) => {
    const probe = template.cloneNode(false);
    probe.style.height = "auto";
    probe.style.minHeight = "0";
    document.body.append(probe);
    const measure = (blocks) => {
      probe.innerHTML = blocks.map((block) => block.html).join("");
      const last = probe.lastElementChild;
      if (!last) return 0;
      const style = window.getComputedStyle(probe);
      const contentTop =
        probe.getBoundingClientRect().top + (parseFloat(style.paddingTop) || 0) + (parseFloat(style.borderTopWidth) || 0);
      return last.getBoundingClientRect().bottom - contentTop;
    };
    measure.remove = () => probe.remove();
    return measure;
  };

  // Without a layout probe, sum the block heights (an upper bound).
  const sumHeights = (blocks) => blocks.reduce((total, block) => total + block.height, 0);

  const paginate = (blocks, maxHeight, measure = sumHeights) => {
    const pages = [];
    let current = [];

    const fits = (list) => measure(list) <= maxHeight;
    const flush = () => {
      if (!current.length) return;
      pages.push({ blocks: current, overflow: !fits(current) });
      current = [];
    };
    const add = (block) => {
      if (!current.length || fits([...current, block])) {
        current.push(block);
        return;
      }
      // Move a trailing heading and its title lines along with this block,
      // unless that would empty the page or not fit on the next one.
      let keep = 0;
      while (keep < current.length - 1 && current[current.length - 1 - keep].keepWithNext) keep += 1;
      const carried = keep && fits([...current.slice(-keep), block]) ? current.slice(-keep) : [];
      current = current.slice(0, current.length - carried.length);
      flush();
      current = [...carried, block];
    };

    for (const block of blocks) {
      if (block.pageBreak) {
        flush();
        continue;
      }
      if (block.fragments?.length && (block.height > maxHeight || !fits([...current, block]))) {
        block.fragments.forEach(add);
        continue;
      }
      add(block);
    }
    flush();
    return pages.length ? pages : [{ blocks: [], overflow: false }];
  };

  // Measures the CV, splits it into pages and replaces the measure root with
  // one .resume-page per page. Returns the page count and the 1-based numbers
  // of pages whose content does not fit (a single block taller than a page).
  const render = ({ maxContentHeight }) => {
    const measureRoot = document.querySelector(".resume-measure-root");
    const printRoot = document.querySelector(".resume-print-root");
    const measure = layoutProbe(measureRoot);
    const pages = paginate(measureBlocks(measureRoot), maxContentHeight, measure);
    measure.remove();
    for (const page of pages) {
      const article = measureRoot.cloneNode(false);
      article.classList.remove("resume-measure-root");
      article.style.height = article.style.minHeight;
      article.innerHTML = page.blocks.map((block) => block.html).join("");
      printRoot.append(article);
    }
    measureRoot.remove();
    return {
      pageCount: pages.length,
      overflowPages: pages.flatMap((page, index) => (page.overflow ? [index + 1] : [])),
    };
  };

  window.CvPagination = { measureBlocks, paginate, render };
})();
