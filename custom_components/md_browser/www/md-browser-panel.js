/**
 * MD Browser — sidebar panel: folder tree on the left, the selected Markdown page in the middle.
 *
 * Thin client over the md_browser/* WebSocket commands. The server reads, renders and sanitizes
 * every page; this file only:
 *  - builds the tree and the breadcrumb with textContent (file names are never parsed as HTML);
 *  - puts the server's sanitized HTML in the page (the only innerHTML of the file);
 *  - handles clicks in the page: links to the panel stay in Home Assistant, anchors scroll,
 *    anything else opens in a new tab without access to this window (noopener).
 * The address bar carries the open file (/<panel>/<path>), so back/forward and bookmarks work.
 */

const DOMAIN = "md_browser";
const ASSET_PREFIX = "/api/md_browser/asset/";
const INDEX_NAMES = ["readme.md", "index.md", "readme.markdown", "index.markdown"];

const I18N = {
  en: {
    refresh: "Reload the folder",
    filter: "Filter files",
    tree: "Files",
    loading: "Loading…",
    empty: "No Markdown file in this folder.",
    truncated: "Very large folder: only part of it is listed.",
    pick: "Pick a file on the left.",
    notFound: "File not found.",
    tooLarge: "This file is too large to be shown.",
    error: "Error: {msg}",
    noMatch: "No file matches.",
  },
  fr: {
    refresh: "Recharger le dossier",
    filter: "Filtrer les fichiers",
    tree: "Fichiers",
    loading: "Chargement…",
    empty: "Aucun fichier Markdown dans ce dossier.",
    truncated: "Dossier très volumineux : seule une partie est listée.",
    pick: "Choisis un fichier à gauche.",
    notFound: "Fichier introuvable.",
    tooLarge: "Ce fichier est trop volumineux pour être affiché.",
    error: "Erreur : {msg}",
    noMatch: "Aucun fichier ne correspond.",
  },
};

const STYLE = `
  :host { display: flex; flex-direction: column; height: 100vh; height: 100dvh; background: var(--primary-background-color); color: var(--primary-text-color); }
  .toolbar { flex: none; display: flex; align-items: center; gap: 4px; height: var(--header-height, 56px); padding: 0 12px 0 4px;
    box-sizing: border-box; background: var(--app-header-background-color); color: var(--app-header-text-color, white);
    border-bottom: var(--app-header-border-bottom, none); }
  .toolbar .title { flex: 1; font-size: 20px; margin-left: 12px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  button.icon { background: none; border: none; color: inherit; cursor: pointer; padding: 8px; border-radius: 50%; display: inline-flex; }
  button.icon:hover { background: rgba(127,127,127,.15); }
  .layout { display: flex; flex: 1; min-height: 0; }
  aside { width: 300px; min-width: 220px; max-width: 40%; display: flex; flex-direction: column; border-right: 1px solid var(--divider-color);
    background: var(--card-background-color, var(--primary-background-color)); }
  aside input { margin: 8px; padding: 8px 10px; border-radius: 6px; border: 1px solid var(--divider-color);
    background: var(--primary-background-color); color: var(--primary-text-color); font: inherit; }
  .tree { flex: 1; overflow: auto; padding: 0 4px 16px; font-size: 14px; }
  .tree ul { list-style: none; margin: 0; padding-left: 14px; }
  .tree > ul { padding-left: 0; }
  .node { display: flex; align-items: center; gap: 4px; padding: 4px 6px; border-radius: 6px; cursor: pointer; user-select: none;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .node:hover { background: rgba(127,127,127,.12); }
  .node.selected { background: rgba(var(--rgb-primary-color, 3,169,244), .18); color: var(--primary-color); font-weight: 500; }
  .node ha-icon { --mdc-icon-size: 18px; flex: none; color: var(--secondary-text-color); }
  .node .label { overflow: hidden; text-overflow: ellipsis; }
  .node .sub { color: var(--secondary-text-color); font-size: 12px; margin-left: 4px; }
  main { flex: 1; overflow: auto; min-width: 0; }
  .page { max-width: 960px; margin: 0 auto; padding: 16px 32px 64px; }
  .crumbs { font-size: 13px; color: var(--secondary-text-color); margin-bottom: 8px; word-break: break-all; }
  .crumbs a { color: inherit; cursor: pointer; text-decoration: none; }
  .crumbs a:hover { text-decoration: underline; }
  .notice { padding: 24px; color: var(--secondary-text-color); }
  .notice.small { padding: 8px 12px; font-size: 12px; }
  .listing a { display: flex; align-items: center; gap: 8px; padding: 6px 0; color: var(--primary-color); cursor: pointer; text-decoration: none; }
  .md { line-height: 1.6; overflow-wrap: break-word; }
  .md h1, .md h2 { border-bottom: 1px solid var(--divider-color); padding-bottom: .3em; }
  .md h1, .md h2, .md h3, .md h4, .md h5, .md h6 { margin: 1.4em 0 .6em; line-height: 1.25; scroll-margin-top: 16px; }
  .md a { color: var(--primary-color); }
  .md a:not([href]) { color: inherit; text-decoration: underline dotted; }
  .md img { max-width: 100%; height: auto; }
  .md code { font-family: var(--code-font-family, monospace); font-size: 90%; padding: .15em .35em; border-radius: 4px;
    background: rgba(127,127,127,.15); }
  .md pre { padding: 12px 16px; overflow: auto; border-radius: 8px; background: rgba(127,127,127,.12); line-height: 1.45; }
  .md pre code { padding: 0; background: none; font-size: 85%; }
  .md blockquote { margin: 0 0 1em; padding: 0 1em; color: var(--secondary-text-color); border-left: 4px solid var(--divider-color); }
  .md table { border-collapse: collapse; display: block; overflow: auto; margin: 1em 0; }
  .md th, .md td { border: 1px solid var(--divider-color); padding: 6px 12px; }
  .md tr:nth-child(2n) { background: rgba(127,127,127,.06); }
  .md hr { border: none; border-top: 1px solid var(--divider-color); margin: 1.5em 0; }
  .md ul.contains-task-list { list-style: none; padding-left: 1.2em; }
  .md .footnotes { font-size: 90%; color: var(--secondary-text-color); }
  .md details { margin: 1em 0; }
  .md summary { cursor: pointer; }
  :host([narrow]) aside { position: absolute; z-index: 2; top: var(--header-height, 56px); bottom: 0; left: 0; width: 85%; max-width: none; box-shadow: 2px 0 8px rgba(0,0,0,.3); }
  :host([narrow]) aside[hidden] { display: none; }
  :host([narrow]) .page { padding: 12px 16px 48px; }
  .layout { position: relative; }
`;

class MdBrowserPanel extends HTMLElement {
  constructor() {
    super();
    this._tree = null; // {children, truncated}
    this._expanded = new Set();
    this._filter = "";
    this._current = null; // relative path shown ("" = root)
    this._request = 0;
    this._treeOpen = false;
    this.attachShadow({ mode: "open" });
  }

  // --- Properties given by Home Assistant ---------------------------------------------------

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (this._menu) this._menu.hass = hass;
    if (first) {
      this._lang = (hass.language || "en").startsWith("fr") ? "fr" : "en";
      this._build();
      this._loadTree();
      if (this._route) this._showRoute();
    }
  }

  set narrow(narrow) {
    this._narrow = narrow;
    this.toggleAttribute("narrow", !!narrow);
    if (this._menu) this._menu.narrow = narrow;
    this._syncTreeVisibility();
  }

  set panel(panel) {
    this._panel = panel;
    if (this._titleEl) this._titleEl.textContent = panel.title || "MD Browser";
  }

  set route(route) {
    const changed = route?.path !== this._route?.path;
    this._route = route;
    if (this._hass && changed) this._showRoute();
  }

  get _entryId() {
    return this._panel?.config?.entry_id;
  }

  get _panelUrl() {
    return "/" + (this._panel?.url_path || "");
  }

  _t(key, vars = {}) {
    const text = (I18N[this._lang] || I18N.en)[key] || I18N.en[key] || key;
    return text.replace(/\{(\w+)\}/g, (_, name) => vars[name] ?? "");
  }

  // --- Layout -------------------------------------------------------------------------------

  _build() {
    const root = this.shadowRoot;
    root.innerHTML = "";
    const style = document.createElement("style");
    style.textContent = STYLE;

    const toolbar = el("div", "toolbar");
    this._menu = document.createElement("ha-menu-button");
    this._menu.hass = this._hass;
    this._menu.narrow = this._narrow;
    this._titleEl = el("div", "title", this._panel?.title || "MD Browser");
    this._treeButton = iconButton("mdi:file-tree", this._t("tree"), () => {
      this._treeOpen = !this._treeOpen;
      this._syncTreeVisibility();
    });
    const refresh = iconButton("mdi:refresh", this._t("refresh"), () => {
      this._loadTree();
      this._showRoute();
    });
    toolbar.append(this._menu, this._titleEl, this._treeButton, refresh);

    const layout = el("div", "layout");
    this._aside = document.createElement("aside");
    const filter = document.createElement("input");
    filter.type = "search";
    filter.placeholder = this._t("filter");
    filter.setAttribute("aria-label", this._t("filter"));
    filter.addEventListener("input", () => {
      this._filter = filter.value.trim().toLowerCase();
      this._renderTree();
    });
    this._treeEl = el("nav", "tree");
    this._aside.append(filter, this._treeEl);

    this._main = document.createElement("main");
    this._main.addEventListener("click", (ev) => this._onPageClick(ev));
    layout.append(this._aside, this._main);

    root.append(style, toolbar, layout);
    this._syncTreeVisibility();
  }

  _syncTreeVisibility() {
    if (!this._aside) return;
    this._aside.hidden = !!this._narrow && !this._treeOpen;
    this._treeButton.style.display = this._narrow ? "" : "none";
  }

  // --- Tree ---------------------------------------------------------------------------------

  async _loadTree() {
    this._treeEl.replaceChildren(el("div", "notice", this._t("loading")));
    try {
      this._tree = await this._hass.callWS({ type: `${DOMAIN}/tree`, entry_id: this._entryId });
    } catch (err) {
      this._tree = null;
      this._treeEl.replaceChildren(el("div", "notice", this._t("error", { msg: err.message || err.code })));
      return;
    }
    this._renderTree();
    if (this._current !== null && this._findNode(this._current)?.children) this._showRoute();
  }

  _renderTree() {
    if (!this._tree) return;
    const children = this._tree.children;
    const nodes = [];
    if (!children.length) {
      nodes.push(el("div", "notice", this._t("empty")));
    } else if (this._filter) {
      const matches = flatten(children).filter((n) => n.path.toLowerCase().includes(this._filter));
      const list = el("ul");
      for (const node of matches.slice(0, 500)) list.append(this._fileItem(node, true));
      nodes.push(matches.length ? list : el("div", "notice", this._t("noMatch")));
    } else {
      nodes.push(this._list(children));
    }
    if (this._tree.truncated) nodes.push(el("div", "notice small", this._t("truncated")));
    this._treeEl.replaceChildren(...nodes);
  }

  _list(children) {
    const list = el("ul");
    for (const node of children) {
      if (!node.children) {
        list.append(this._fileItem(node, false));
        continue;
      }
      const open = this._expanded.has(node.path);
      const item = el("li");
      const row = el("div", "node" + (node.path === this._current ? " selected" : ""));
      row.title = node.path;
      row.append(icon(open ? "mdi:folder-open" : "mdi:folder"), el("span", "label", node.name));
      row.addEventListener("click", () => {
        if (open) this._expanded.delete(node.path);
        else this._expanded.add(node.path);
        this._renderTree();
      });
      item.append(row);
      if (open) item.append(this._list(node.children));
      list.append(item);
    }
    return list;
  }

  _fileItem(node, showPath) {
    const item = el("li");
    const row = el("div", "node" + (node.path === this._current ? " selected" : ""));
    row.title = node.path;
    row.append(icon("mdi:language-markdown-outline"), el("span", "label", node.name));
    if (showPath && node.path.includes("/")) {
      row.append(el("span", "sub", node.path.slice(0, node.path.lastIndexOf("/"))));
    }
    row.addEventListener("click", () => {
      this._treeOpen = false;
      this._syncTreeVisibility();
      this._navigate(this._urlFor(node.path));
    });
    item.append(row);
    return item;
  }

  _findNode(path) {
    if (!this._tree) return null;
    if (path === "") return { children: this._tree.children, path: "" };
    let nodes = this._tree.children;
    let found = null;
    for (const part of path.split("/")) {
      found = (nodes || []).find((n) => n.name === part);
      if (!found) return null;
      nodes = found.children;
    }
    return found;
  }

  _expandTo(path) {
    const parts = path.split("/");
    for (let i = 1; i < parts.length; i++) this._expanded.add(parts.slice(0, i).join("/"));
  }

  // --- Navigation ---------------------------------------------------------------------------

  _urlFor(path) {
    return path ? `${this._panelUrl}/${path.split("/").map(encodeURIComponent).join("/")}` : this._panelUrl;
  }

  _navigate(url) {
    history.pushState(null, "", url);
    window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
  }

  _routePath() {
    const raw = (this._route?.path || "").replace(/^\/+|\/+$/g, "");
    if (!raw) return "";
    try {
      return raw.split("/").map(decodeURIComponent).join("/");
    } catch (_err) {
      return null;
    }
  }

  async _showRoute() {
    const path = this._routePath();
    const request = ++this._request;
    if (path === null) return this._showNotice(this._t("notFound"));
    this._current = path;
    if (path) this._expandTo(path);
    this._renderTree();

    const lower = path.toLowerCase();
    const isPage = lower.endsWith(".md") || lower.endsWith(".markdown");
    if (isPage) return this._showPage(path, request);

    // A folder (or the root): its README/index if there is one, else its content.
    if (!this._tree) return this._showNotice(this._t("loading"));
    const node = this._findNode(path);
    if (!node || !node.children) return this._showNotice(this._t("notFound"));
    if (path) this._expanded.add(path);
    this._renderTree();
    const index = node.children.find((n) => !n.children && INDEX_NAMES.includes(n.name.toLowerCase()));
    if (index) return this._showPage(index.path, request, path);
    if (!path) return this._showNotice(node.children.length ? this._t("pick") : this._t("empty"));
    this._showListing(node);
  }

  async _showPage(path, request, crumbPath = path) {
    let result;
    try {
      result = await this._hass.callWS({ type: `${DOMAIN}/page`, entry_id: this._entryId, path });
    } catch (err) {
      if (request !== this._request) return;
      if (err.code === "not_found") return this._showNotice(this._t("notFound"), crumbPath);
      if (err.code === "too_large") return this._showNotice(this._t("tooLarge"), crumbPath);
      return this._showNotice(this._t("error", { msg: err.message || err.code }), crumbPath);
    }
    if (request !== this._request) return; // the user has moved on
    const page = el("div", "page");
    const article = el("article", "md");
    // Sanitized on the server (nh3 allowlist, see render.py): the only HTML string inserted here.
    article.innerHTML = result.html;
    page.append(this._crumbs(crumbPath), article);
    this._main.replaceChildren(page);
    this._main.scrollTop = 0;
    this._scrollToHash();
  }

  _showListing(node) {
    const page = el("div", "page");
    const listing = el("div", "listing");
    for (const child of node.children) {
      const link = el("a");
      link.append(icon(child.children ? "mdi:folder" : "mdi:language-markdown-outline"), el("span", "", child.name));
      link.addEventListener("click", () => this._navigate(this._urlFor(child.path)));
      listing.append(link);
    }
    page.append(this._crumbs(node.path), listing);
    this._main.replaceChildren(page);
  }

  _showNotice(text, crumbPath) {
    const page = el("div", "page");
    if (crumbPath) page.append(this._crumbs(crumbPath));
    page.append(el("div", "notice", text));
    this._main.replaceChildren(page);
  }

  _crumbs(path) {
    const crumbs = el("div", "crumbs");
    const home = el("a", "", this._panel?.title || "MD Browser");
    home.addEventListener("click", () => this._navigate(this._panelUrl));
    crumbs.append(home);
    const parts = path ? path.split("/") : [];
    parts.forEach((part, i) => {
      crumbs.append(document.createTextNode(" / "));
      if (i === parts.length - 1) {
        crumbs.append(document.createTextNode(part));
      } else {
        const link = el("a", "", part);
        const target = parts.slice(0, i + 1).join("/");
        link.addEventListener("click", () => this._navigate(this._urlFor(target)));
        crumbs.append(link);
      }
    });
    return crumbs;
  }

  _scrollToHash() {
    const id = decodeSafe(location.hash.slice(1));
    if (id) this._scrollToId(id);
  }

  _scrollToId(id) {
    const target = this._main.querySelector(`[id="${CSS.escape(id)}"]`);
    if (target) target.scrollIntoView({ block: "start" });
  }

  // --- Clicks inside a page -----------------------------------------------------------------

  _onPageClick(ev) {
    if (ev.defaultPrevented || ev.button !== 0) return;
    const link = ev.composedPath().find((n) => n instanceof HTMLAnchorElement);
    if (!link || !this._main.contains(link) || !link.closest(".md")) return;
    const href = link.getAttribute("href");
    ev.preventDefault();
    if (!href) return; // link refused by the server (outside the folder, missing...)

    if (href.startsWith("#")) {
      history.replaceState(history.state, "", href);
      this._scrollToId(decodeSafe(href.slice(1)));
      return;
    }
    const base = this._panelUrl;
    if (href === base || href.startsWith(base + "/") || href.startsWith(base + "#")) {
      if (ev.ctrlKey || ev.metaKey || ev.shiftKey) {
        window.open(href, "_blank", "noopener");
        return;
      }
      this._navigate(href);
      return;
    }
    if (href.startsWith(ASSET_PREFIX) || /^(https?:|mailto:)/i.test(href)) {
      window.open(href, "_blank", "noopener,noreferrer");
    }
  }
}

// --- Helpers (DOM built with textContent only) -----------------------------------------------

function el(tag, className = "", text = undefined) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function icon(name) {
  const node = document.createElement("ha-icon");
  node.icon = name;
  return node;
}

function iconButton(name, label, onClick) {
  const button = el("button", "icon");
  button.type = "button";
  button.title = label;
  button.setAttribute("aria-label", label);
  button.append(icon(name));
  button.addEventListener("click", onClick);
  return button;
}

function flatten(nodes, out = []) {
  for (const node of nodes) {
    if (node.children) flatten(node.children, out);
    else out.push(node);
  }
  return out;
}

function decodeSafe(text) {
  try {
    return decodeURIComponent(text);
  } catch (_err) {
    return text;
  }
}

if (!customElements.get("md-browser-panel")) {
  customElements.define("md-browser-panel", MdBrowserPanel);
}
