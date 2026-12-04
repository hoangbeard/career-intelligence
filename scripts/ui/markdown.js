/* A small, safe Markdown renderer for the dashboard: everything is escaped
   first, then the Markdown the plugin's templates use is turned into HTML
   (headings, paragraphs, lists, task lists, tables, quotes, code, rules,
   links, emphasis). Relative links are resolved against the file's folder. */
(function () {
  "use strict";

  const esc = (s) =>
    String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

  function joinPath(base, rel) {
    const parts = base ? base.split("/") : [];
    for (const piece of rel.split("/")) {
      if (piece === "" || piece === ".") continue;
      if (piece === "..") parts.pop();
      else parts.push(piece);
    }
    return parts.join("/");
  }

  // Where a link in a workspace file should go inside the dashboard.
  function resolveLink(href, base, linkFor) {
    if (/^(https?:|mailto:|tel:)/i.test(href)) return { href, external: true };
    if (href.startsWith("#")) return { href: "", external: false };
    const [path, anchor] = href.split("#");
    const target = joinPath(base, decodeURI(path));
    return { href: linkFor ? linkFor(target, anchor) : "#/doc/" + encodeURI(target), external: false };
  }

  function inline(text, base, linkFor) {
    // Code spans first, so their content is left alone.
    const codes = [];
    let s = text.replace(/`([^`]+)`/g, (_, c) => {
      codes.push(c);
      return "\u0000" + (codes.length - 1) + "\u0000";
    });
    s = esc(s);
    s = s.replace(/!\[([^\]]*)\]\(([^)\s]+)\)/g, (_, alt) => esc(alt));
    s = s.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (_, label, href) => {
      const link = resolveLink(href.replace(/&amp;/g, "&"), base, linkFor);
      if (!link.href) return label;
      const attrs = link.external ? ' target="_blank" rel="noopener noreferrer"' : "";
      return `<a href="${esc(link.href)}"${attrs}>${label}</a>`;
    });
    s = s.replace(/&lt;(https?:\/\/[^\s&]+)&gt;/g, (_, url) => `<a href="${url}" target="_blank" rel="noopener noreferrer">${url}</a>`);
    s = s.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    s = s.replace(/(^|[^\w*])\*([^*\s][^*]*)\*(?!\w)/g, "$1<em>$2</em>");
    s = s.replace(/(^|[^\w])_([^_\s][^_]*)_(?!\w)/g, "$1<em>$2</em>");
    s = s.replace(/~~([^~]+)~~/g, "<del>$1</del>");
    s = s.replace(/\u0000(\d+)\u0000/g, (_, i) => `<code>${esc(codes[Number(i)])}</code>`);
    return s;
  }

  function splitRow(line) {
    let row = line.trim();
    if (row.startsWith("|")) row = row.slice(1);
    if (row.endsWith("|") && !row.endsWith("\\|")) row = row.slice(0, -1);
    const cells = [];
    let cur = "";
    for (let i = 0; i < row.length; i++) {
      if (row[i] === "\\" && row[i + 1] === "|") {
        cur += "|";
        i++;
      } else if (row[i] === "|") {
        cells.push(cur.trim());
        cur = "";
      } else cur += row[i];
    }
    cells.push(cur.trim());
    return cells;
  }

  function render(source, base, linkFor) {
    let text = String(source || "").replace(/\r\n?/g, "\n");
    text = text.replace(/^---\n[\s\S]*?\n---\n?/, "");
    text = text.replace(/<!--[\s\S]*?-->/g, "");
    const lines = text.split("\n");
    const out = [];
    let i = 0;
    const isTableSep = (l) => /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$/.test(l);
    const isList = (l) => /^\s*([-*+]|\d+[.)])\s+/.test(l);

    while (i < lines.length) {
      const line = lines[i];
      if (/^\s*$/.test(line)) {
        i++;
        continue;
      }
      const fence = line.match(/^\s*(```|~~~)(.*)$/);
      if (fence) {
        const body = [];
        i++;
        while (i < lines.length && !lines[i].trim().startsWith(fence[1])) body.push(lines[i++]);
        i++;
        out.push(`<pre><code>${esc(body.join("\n"))}</code></pre>`);
        continue;
      }
      const heading = line.match(/^(#{1,6})\s+(.*?)\s*#*\s*$/);
      if (heading) {
        const level = heading[1].length;
        const id = heading[2].toLowerCase().replace(/[^\w\s-]/g, "").trim().replace(/\s+/g, "-");
        out.push(`<h${level} id="${esc(id)}">${inline(heading[2], base, linkFor)}</h${level}>`);
        i++;
        continue;
      }
      if (/^\s*([-*_])(\s*\1){2,}\s*$/.test(line)) {
        out.push("<hr />");
        i++;
        continue;
      }
      if (line.includes("|") && i + 1 < lines.length && isTableSep(lines[i + 1])) {
        const head = splitRow(line);
        const align = splitRow(lines[i + 1]).map((c) => (/^:-+:$/.test(c) ? "center" : /-:$/.test(c) ? "right" : ""));
        i += 2;
        const rows = [];
        while (i < lines.length && lines[i].includes("|") && lines[i].trim() !== "") rows.push(splitRow(lines[i++]));
        const cell = (tag, c, k) => `<${tag}${align[k] ? ` class="a-${align[k]}"` : ""}>${inline(c, base, linkFor)}</${tag}>`;
        if (head.every((c) => !c.trim())) {
          // `| | |` header: a list of facts. No empty header bar; the first column is the label.
          out.push(
            '<div class="table-wrap"><table class="facts"><tbody>' +
              rows.map((r) => "<tr>" + head.map((_, k) => cell(k === 0 ? "th" : "td", r[k] || "", k)).join("") + "</tr>").join("") +
              "</tbody></table></div>"
          );
          continue;
        }
        out.push(
          '<div class="table-wrap"><table><thead><tr>' +
            head.map((c, k) => cell("th", c, k)).join("") +
            "</tr></thead><tbody>" +
            rows.map((r) => "<tr>" + head.map((_, k) => cell("td", r[k] || "", k)).join("") + "</tr>").join("") +
            "</tbody></table></div>"
        );
        continue;
      }
      if (/^\s*>/.test(line)) {
        const body = [];
        while (i < lines.length && /^\s*>/.test(lines[i])) body.push(lines[i++].replace(/^\s*>\s?/, ""));
        out.push(`<blockquote>${render(body.join("\n"), base, linkFor)}</blockquote>`);
        continue;
      }
      if (isList(line)) {
        out.push(renderList(lines, i, base, linkFor, (next) => (i = next)));
        continue;
      }
      // Definition-style lines used in CVs (": text") join the paragraph.
      const para = [];
      while (
        i < lines.length &&
        !/^\s*$/.test(lines[i]) &&
        !/^(#{1,6})\s/.test(lines[i]) &&
        !isList(lines[i]) &&
        !/^\s*>/.test(lines[i]) &&
        !/^\s*(```|~~~)/.test(lines[i]) &&
        !(lines[i].includes("|") && i + 1 < lines.length && isTableSep(lines[i + 1]))
      ) {
        para.push(lines[i++].trim());
      }
      out.push(`<p>${para.map((p) => inline(p, base, linkFor)).join("<br />")}</p>`);
    }
    return out.join("\n");
  }

  function renderList(lines, start, base, linkFor, setNext) {
    const indentOf = (l) => l.match(/^\s*/)[0].length;
    const baseIndent = indentOf(lines[start]);
    const ordered = /^\s*\d+[.)]\s/.test(lines[start]);
    const items = [];
    let i = start;
    while (i < lines.length) {
      const l = lines[i];
      if (/^\s*$/.test(l)) {
        if (i + 1 < lines.length && /^\s*([-*+]|\d+[.)])\s+/.test(lines[i + 1]) && indentOf(lines[i + 1]) >= baseIndent) {
          i++;
          continue;
        }
        break;
      }
      const m = l.match(/^(\s*)([-*+]|\d+[.)])\s+(.*)$/);
      if (m && m[1].length === baseIndent) {
        items.push({ text: m[3], children: [] });
        i++;
      } else if (indentOf(l) > baseIndent && items.length) {
        const item = items[items.length - 1];
        // A wrapped line of the item's own text, not a nested block.
        if (!item.children.length && !/^\s*([-*+]|\d+[.)])\s+/.test(l) && !/^\s*(```|>|\|)/.test(l)) item.text += " " + l.trim();
        else item.children.push(l);
        i++;
      } else break;
    }
    setNext(i);
    const tag = ordered ? "ol" : "ul";
    const html = items.map((item) => {
      let text = item.text;
      let box = "";
      const task = text.match(/^\[([ xX])\]\s+(.*)$/);
      if (task) {
        box = `<span class="task ${task[1] === " " ? "" : "done"}" aria-hidden="true"></span>`;
        text = task[2];
      }
      const nested = item.children.length ? render(item.children.map((c) => c.slice(baseIndent + 2)).join("\n"), base, linkFor) : "";
      return `<li${task ? ' class="task-item"' : ""}>${box}${inline(text, base, linkFor)}${nested}</li>`;
    });
    return `<${tag}>${html.join("")}</${tag}>`;
  }

  window.Markdown = { render, esc, joinPath };
})();
