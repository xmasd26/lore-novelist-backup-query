#!/usr/bin/env python3
"""Novelist backup (.nov) keyword query tool.

Standard library only. Imports a Novelist backup into a deterministic
library JSON, searches it, manages a separate annotation/supplement
layer, and can render a single-file HTML viewer.

The .nov parsing is based on observing backup files; Novelist does not
publish an official backup-format specification. This tool is not
affiliated with Novelist.
"""
import argparse
import hashlib
import html
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

LIBRARY_FORMAT = "novelist-query-library"
ANNOTATION_FORMAT = "novelist-query-annotations"
FORMAT_VERSION = 1

DEFAULT_CONFIG = {
    "collections": [
        {"id": "settings", "name": "設定卡",
         "source": {"zone": "plot", "categories": "*"}},
        {"id": "chapters", "name": "章節",
         "source": {"zone": "write", "only_in_organize": True}},
        {"id": "other", "name": "其他頁面",
         "source": {"zone": "write", "not_in_organize": True}},
    ],
    "relations": {"scene_items": True, "item_relationships": True,
                  "section_scenes": True},
    "exclude": {"markers": [], "match_fields": ["title", "status", "subtitle"],
                "skip_empty": True},
    "duplicates": {"key": "title", "strategy": "keep-both"},
}


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"))


def fingerprint(obj):
    return hashlib.sha256(canonical(obj).encode("utf-8")).hexdigest()


def write_canonical(path, obj):
    text = json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    Path(path).write_text(text, encoding="utf-8")
    return text


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------- .nov import

def load_nov(path):
    raw = Path(path).read_bytes()
    try:
        data = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise SystemExit(f"無法解析備份檔（預期為 JSON 格式的 .nov）：{exc}")
    if not isinstance(data, dict) or "categories" not in data:
        raise SystemExit("備份檔結構不符合預期：找不到 categories 欄位。"
                         "請確認這是 Novelist 的備份檔。")
    return data


def status_titles(data):
    return {s.get("code"): s.get("title", "") for s in data.get("statuses", [])}


def organize_index(data):
    """Return (scene_code -> placement, section cards list).

    Placement records book title, section path and a sortable order key
    derived from rankings along the section tree.
    """
    placement = {}
    sections = []

    def walk(section, book_title, path, order):
        title = section.get("title", "")
        here = path + [title]
        here_order = order + [section.get("ranking", 0)]
        scene_codes = [s.get("code") for s in section.get("section_scenes", [])]
        sections.append({
            "code": section.get("code"), "title": title,
            "book_title": book_title, "path": here, "order": here_order,
            "scene_codes": scene_codes,
        })
        for scene in section.get("section_scenes", []):
            placement[scene.get("code")] = {
                "book_title": book_title, "section_path": here,
                "order": here_order + [scene.get("ranking", 0)],
            }
        for child in sorted(section.get("sections", []),
                            key=lambda s: s.get("ranking", 0)):
            walk(child, book_title, here, here_order)

    for book in sorted(data.get("books", []), key=lambda b: b.get("ranking", 0)):
        for section in sorted(book.get("sections", []),
                              key=lambda s: s.get("ranking", 0)):
            walk(section, book.get("title", ""), [], [book.get("ranking", 0)])
    return placement, sections


def card_fingerprint(card):
    content = {k: card.get(k) for k in
               ("kind", "title", "subtitle", "body", "status", "extras")}
    return fingerprint(content)


def make_card(card_id, collection, kind, title, subtitle, body, status,
              order, source, extras=None):
    card = {
        "id": card_id, "collection": collection, "kind": kind,
        "title": title or "", "subtitle": subtitle or "",
        "body": body or "", "status": status or "",
        "order": order, "source": source, "extras": extras or {},
    }
    card["fingerprint"] = card_fingerprint(card)
    return card


def excluded(card, cfg):
    markers = cfg.get("exclude", {}).get("markers", [])
    fields = cfg.get("exclude", {}).get("match_fields",
                                         ["title", "status", "subtitle"])
    for marker in markers:
        if not marker:
            continue
        for field in fields:
            if marker in str(card.get(field, "")):
                return True
    return False


def is_empty(card):
    return not (card["body"].strip() or card["subtitle"].strip())


def build_cards(data, cfg):
    statuses = status_titles(data)
    placement, sections = organize_index(data)
    cards, relations = [], []

    def add(card, collection_cfg):
        if excluded(card, cfg):
            return False
        skip_empty = collection_cfg.get(
            "skip_empty", cfg.get("exclude", {}).get("skip_empty", True))
        if skip_empty and is_empty(card):
            return False
        cards.append(card)
        return True

    for coll in cfg["collections"]:
        src = coll.get("source", {})
        zone = src.get("zone")
        if zone == "plot":
            wanted = src.get("categories", "*")
            skip_cats = set(src.get("exclude_categories", []))
            for cat in sorted(data.get("categories", []),
                              key=lambda c: c.get("ranking", 0)):
                if wanted != "*" and cat.get("title") not in wanted \
                        and cat.get("code") not in wanted:
                    continue
                if cat.get("title") in skip_cats or cat.get("code") in skip_cats:
                    continue
                for item in sorted(cat.get("items", []),
                                   key=lambda i: i.get("ranking", 0)):
                    extras = {}
                    if item.get("item_names"):
                        extras["names"] = [n.get("name", "") for n in
                                           sorted(item["item_names"],
                                                  key=lambda n: n.get("ranking", 0))]
                    if item.get("item_notes"):
                        extras["notes"] = [n.get("text", "") for n in
                                           sorted(item["item_notes"],
                                                  key=lambda n: n.get("ranking", 0))]
                    add(make_card(
                        f"plot:item:{item.get('code')}", coll["id"], "plot-item",
                        item.get("title"), item.get("synopsis"), item.get("text"),
                        statuses.get(item.get("status"), item.get("status", "")),
                        [cat.get("ranking", 0), item.get("ranking", 0)],
                        {"zone": "plot", "category": cat.get("title", "")},
                        extras), coll)
        elif zone == "write":
            for scene in sorted(data.get("scenes", []),
                                key=lambda s: s.get("ranking", 0)):
                place = placement.get(scene.get("code"))
                if src.get("only_in_organize") and not place:
                    continue
                if src.get("not_in_organize") and place:
                    continue
                extras = {}
                if scene.get("scene_notes"):
                    extras["notes"] = [n.get("text", "") for n in
                                       sorted(scene["scene_notes"],
                                              key=lambda n: n.get("ranking", 0))]
                order = place["order"] if place else [scene.get("ranking", 0)]
                source = {"zone": "write"}
                if place:
                    source["book"] = place["book_title"]
                    source["section_path"] = place["section_path"]
                add(make_card(
                    f"write:scene:{scene.get('code')}", coll["id"], "scene",
                    scene.get("title"), scene.get("synopsis"), scene.get("text"),
                    statuses.get(scene.get("status"), scene.get("status", "")),
                    order, source, extras), coll)
        elif zone == "organize":
            for section in sections:
                if src.get("sections_without_scenes") and section["scene_codes"]:
                    continue
                if src.get("sections_with_scenes") and not section["scene_codes"]:
                    continue
                coll2 = dict(coll)
                coll2.setdefault("skip_empty", False)
                add(make_card(
                    f"organize:section:{section['code']}", coll["id"], "section",
                    section["title"], " / ".join(section["path"][:-1]), "",
                    "", section["order"],
                    {"zone": "organize", "book": section["book_title"],
                     "section_path": section["path"]}), coll2)
        else:
            raise SystemExit(f"設定錯誤：未知的 source.zone「{zone}」"
                             "（可用 plot / write / organize）")

    rel_cfg = cfg.get("relations", {})
    known = {c["id"] for c in cards}
    if rel_cfg.get("scene_items", True):
        for scene in data.get("scenes", []):
            for ref in scene.get("scene_items", []):
                rel = {"id": f"rel:scene-item:{scene.get('code')}:{ref.get('code')}",
                       "type": "scene-item",
                       "from": f"write:scene:{scene.get('code')}",
                       "to": f"plot:item:{ref.get('code')}", "label": ""}
                if rel["from"] in known and rel["to"] in known:
                    relations.append(rel)
    if rel_cfg.get("item_relationships", True):
        for cat in data.get("categories", []):
            for item in cat.get("items", []):
                for ref in item.get("item_relationships", []):
                    rel = {"id": "rel:item-relationship:"
                                 f"{item.get('code')}:{ref.get('other_item')}",
                           "type": "item-relationship",
                           "from": f"plot:item:{item.get('code')}",
                           "to": f"plot:item:{ref.get('other_item')}",
                           "label": ref.get("description", ""),
                           "relevant": bool(ref.get("is_relevant"))}
                    if rel["from"] in known and rel["to"] in known:
                        relations.append(rel)
    if rel_cfg.get("section_scenes", True):
        for section in sections:
            for code in section["scene_codes"]:
                rel = {"id": f"rel:section-scene:{section['code']}:{code}",
                       "type": "section-scene",
                       "from": f"organize:section:{section['code']}",
                       "to": f"write:scene:{code}", "label": ""}
                if rel["to"] in known:
                    relations.append(rel)
    relations.sort(key=lambda r: r["id"])
    return cards, relations


def dedupe(cards, cfg, existing_by_id):
    """Apply the configured duplicate strategy within each collection."""
    dup = cfg.get("duplicates", {})
    strategy = dup.get("strategy", "keep-both")
    key_field = dup.get("key", "title")
    if strategy == "keep-both":
        return cards
    groups = {}
    for card in cards:
        key = (card["collection"],
               card["id"] if key_field == "id" else card["title"].strip())
        groups.setdefault(key, []).append(card)
    out = []
    for key in sorted(groups, key=lambda k: (k[0], str(k[1]))):
        group = sorted(groups[key], key=lambda c: (c["order"], c["id"]))
        if len(group) == 1:
            out.append(group[0])
        elif strategy == "pick-first":
            out.append(group[0])
        elif strategy == "pick-last":
            out.append(group[-1])
        elif strategy == "latest":
            # The copy already in the existing library is the older one;
            # a changed copy from this import becomes the final version.
            changed = [c for c in group
                       if existing_by_id.get(c["id"], {}).get("fingerprint")
                       != c["fingerprint"]]
            out.append(changed[-1] if changed else group[-1])
        elif strategy == "merge":
            merged = dict(group[0])
            bodies = []
            for c in group:
                if c["body"] and c["body"] not in bodies:
                    bodies.append(c["body"])
            merged["body"] = "\n\n".join(bodies)
            merged["merged_from"] = [c["id"] for c in group]
            merged["fingerprint"] = card_fingerprint(merged)
            out.append(merged)
        else:
            raise SystemExit(f"設定錯誤：未知的 duplicates.strategy「{strategy}」"
                             "（可用 pick-first / pick-last / merge / latest / keep-both）")
    return out


def import_nov(nov_path, cfg, existing=None):
    data = load_nov(nov_path)
    cards, relations = build_cards(data, cfg)
    existing_by_id = {c["id"]: c for c in (existing or {}).get("cards", [])}
    cards = dedupe(cards, cfg, existing_by_id)
    cards.sort(key=lambda c: (c["collection"], c["order"], c["id"]))
    library = {
        "format": LIBRARY_FORMAT, "format_version": FORMAT_VERSION,
        "project": {"id": data.get("code", ""), "title": data.get("title", ""),
                    "description": data.get("description", "")},
        "collections": [{"id": c["id"], "name": c.get("name", c["id"])}
                        for c in cfg["collections"]],
        "cards": cards, "relations": relations,
    }
    new_by_id = {c["id"]: c for c in cards}
    report = {
        "added": sorted(set(new_by_id) - set(existing_by_id)),
        "changed": sorted(i for i in set(new_by_id) & set(existing_by_id)
                          if new_by_id[i]["fingerprint"]
                          != existing_by_id[i]["fingerprint"]),
        "unchanged": sorted(i for i in set(new_by_id) & set(existing_by_id)
                            if new_by_id[i]["fingerprint"]
                            == existing_by_id[i]["fingerprint"]),
        "removed": sorted(set(existing_by_id) - set(new_by_id)),
    }
    return library, report


# ---------------------------------------------------------------- annotations

def annotation_id(target_id, kind, body):
    digest = hashlib.sha256(
        f"{target_id}\n{kind}\n{body.strip()}".encode("utf-8")).hexdigest()
    return "ann-" + digest[:16]


def seal_annotation(ann):
    ann = dict(ann)
    ann.pop("fingerprint", None)
    ann["fingerprint"] = fingerprint(ann)
    return ann


def empty_annotations(project_id=""):
    return {"format": ANNOTATION_FORMAT, "format_version": FORMAT_VERSION,
            "project_id": project_id, "annotations": []}


def normalize_annotations(doc):
    anns = [seal_annotation(a) for a in doc.get("annotations", [])]
    anns.sort(key=lambda a: a["id"])
    return {"format": ANNOTATION_FORMAT,
            "format_version": doc.get("format_version", FORMAT_VERSION),
            "project_id": doc.get("project_id", ""), "annotations": anns}


def merge_annotations(a, b, on_conflict="newer"):
    """Merge two annotation documents. Returns (merged, conflicts)."""
    if a.get("project_id") and b.get("project_id") \
            and a["project_id"] != b["project_id"]:
        raise SystemExit("兩份標記檔的 project_id 不同，拒絕合併。")
    by_id = {}
    conflicts = []
    for ann in a.get("annotations", []) + b.get("annotations", []):
        ann = seal_annotation(ann)
        old = by_id.get(ann["id"])
        if old is None or old["fingerprint"] == ann["fingerprint"]:
            by_id[ann["id"]] = ann
            continue
        conflicts.append(ann["id"])
        if on_conflict == "fail":
            raise SystemExit(f"標記衝突：{ann['id']} 兩邊內容不同。")
        if on_conflict == "keep-both":
            keep = dict(ann)
            keep["id"] = ann["id"] + "-" + ann["fingerprint"][:8]
            by_id[keep["id"]] = seal_annotation(keep)
        else:  # newer wins; ties broken by fingerprint for determinism
            winner = max([old, ann],
                         key=lambda x: (x.get("updated_at", ""), x["fingerprint"]))
            by_id[ann["id"]] = winner
    merged = {"format": ANNOTATION_FORMAT, "format_version": FORMAT_VERSION,
              "project_id": a.get("project_id") or b.get("project_id", ""),
              "annotations": list(by_id.values())}
    return normalize_annotations(merged), sorted(set(conflicts))


def apply_placements(library, annotations):
    """Manual placement annotations override a card's collection."""
    if not annotations:
        return library
    placements = {a["target_id"]: a.get("collection")
                  for a in annotations.get("annotations", [])
                  if a.get("kind") == "placement" and a.get("collection")}
    if placements:
        for card in library["cards"]:
            if card["id"] in placements:
                card["collection"] = placements[card["id"]]
    return library


# ---------------------------------------------------------------- search

def searchable_text(card):
    parts = [card["title"], card["subtitle"], card["body"]]
    for value in card.get("extras", {}).values():
        if isinstance(value, list):
            parts.extend(str(v) for v in value)
    return "\n".join(p for p in parts if p)


def snippet(text, keyword, context=40):
    idx = text.lower().find(keyword.lower())
    if idx < 0:
        return ""
    start = max(0, idx - context)
    end = min(len(text), idx + len(keyword) + context)
    piece = text[start:end].replace("\n", " ")
    return ("…" if start else "") + piece + ("…" if end < len(text) else "")


def search(library, keyword, context=40):
    counts = {c["id"]: 0 for c in library["collections"]}
    hits = []
    for card in library["cards"]:
        text = searchable_text(card)
        n = text.lower().count(keyword.lower())
        if n:
            counts[card["collection"]] = counts.get(card["collection"], 0) + 1
            hits.append({"id": card["id"], "collection": card["collection"],
                         "title": card["title"], "occurrences": n,
                         "snippet": snippet(text, keyword, context)})
    return {"keyword": keyword, "counts": counts, "hits": hits}


def neighbors(library, card_id):
    card = next((c for c in library["cards"] if c["id"] == card_id), None)
    if card is None:
        raise SystemExit(f"找不到卡片：{card_id}")
    peers = [c for c in library["cards"] if c["collection"] == card["collection"]]
    peers.sort(key=lambda c: (c["order"], c["id"]))
    idx = peers.index(card)
    return {
        "card": card,
        "previous": peers[idx - 1]["id"] if idx > 0 else None,
        "next": peers[idx + 1]["id"] if idx + 1 < len(peers) else None,
    }


# ---------------------------------------------------------------- viewer

VIEWER_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
body{font-family:system-ui,sans-serif;margin:1rem;line-height:1.6;background:#f4f6f8;color:#1c2733}
@media (prefers-color-scheme:dark){body{background:#20242b;color:#eceff3}.card{background:#2a2f37;border-color:#3d444f}.chip{background:#2a2f37;color:#eceff3}}
#chips{display:flex;gap:.5rem;overflow-x:auto;padding:.5rem 0}
.chip{border:1px solid #999;border-radius:1rem;padding:.2rem .8rem;white-space:nowrap;cursor:pointer;background:#fff}
.chip.hit{background:#dceeff;font-weight:600;color:#1c2733}
.chip.active{outline:2px solid #5b8cc0}
.card{border:1px solid #ccc;border-radius:.5rem;padding:.8rem;margin:.6rem 0;background:#fff}
.supplement{background:#fff7d6;border:1px dashed #c9a227;border-radius:.5rem;padding:.6rem;margin-top:.6rem;color:#1c2733}
.tag{background:#e3eef7;border-radius:.5rem;padding:.05rem .5rem;margin-right:.3rem;color:#1c2733}
mark{background:#ffe58a}
pre{white-space:pre-wrap;font-family:inherit}
.toolbar{display:flex;gap:.5rem;flex-wrap:wrap;margin:.5rem 0}
button{padding:.35rem .8rem;border-radius:.5rem;border:1px solid #999;cursor:pointer}
.snippet{color:#5a6b7a}
</style></head><body>
<h1>__TITLE__</h1>
<div class="toolbar">
<button onclick="document.getElementById('novFile').click()">匯入新備份（.nov）更新資料</button>
<button onclick="document.getElementById('annFile').click()">匯入標記／補充包</button>
<button onclick="exportAnnotations()">匯出標記／補充包</button>
<input id="novFile" type="file" accept=".nov,.json" hidden>
<input id="annFile" type="file" accept=".json" hidden>
<span id="status"></span>
</div>
<input id="q" type="search" placeholder="關鍵字" style="width:100%;padding:.5rem">
<div id="chips"></div><div id="results"></div>
<script>
const EMBEDDED = __DATA__;
const CONFIG = EMBEDDED.config;
const LS_KEY = "novelist-offline:" + (EMBEDDED.project.id || EMBEDDED.project.title || "project");
let DATA = loadLocal() || EMBEDDED;
let active = null, openId = null;
function loadLocal(){ try{ const s = localStorage.getItem(LS_KEY); return s ? JSON.parse(s) : null; }catch(e){ return null; } }
function saveLocal(){ try{ localStorage.setItem(LS_KEY, JSON.stringify(DATA)); }catch(e){} }
const esc = s => String(s==null?"":s).replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
function textOf(c){ return [c.title,c.subtitle,c.body,((c.extras||{}).names||[]).join(" "),((c.extras||{}).notes||[]).join(" ")].join("\\n"); }
function snippetOf(c,q){ if(!q) return ""; const t=textOf(c), i=t.toLowerCase().indexOf(q.toLowerCase()); if(i<0) return "";
  const s=Math.max(0,i-40), e=Math.min(t.length,i+q.length+40);
  return (s?"…":"")+esc(t.slice(s,i))+"<mark>"+esc(t.slice(i,i+q.length))+"</mark>"+esc(t.slice(i+q.length,e)).replace(/\\n/g," ")+(e<t.length?"…":""); }
function render(){
  const q = document.getElementById("q").value.trim();
  const counts = {}; DATA.collections.forEach(c=>counts[c.id]=0);
  const hits = DATA.cards.filter(c=>!q || textOf(c).toLowerCase().includes(q.toLowerCase()));
  hits.forEach(c=>counts[c.collection]=(counts[c.collection]||0)+1);
  document.getElementById("chips").innerHTML = DATA.collections.map(c=>
    `<button class="chip ${counts[c.id]?"hit":""} ${active===c.id?"active":""}" onclick="toggle('${c.id}')">${esc(c.name)}（${counts[c.id]||0}）</button>`).join("");
  const shown = hits.filter(c=>!active || c.collection===active);
  document.getElementById("results").innerHTML = shown.map(c=>{
    const anns = DATA.annotations.filter(a=>a.target_id===c.id);
    const tags = anns.filter(a=>a.kind==="tag").map(a=>`<span class="tag">${esc(a.body)}</span>`).join("");
    const supps = anns.filter(a=>a.kind==="supplement"||a.kind==="note")
      .map(a=>`<div class="supplement"><strong>補充層（非原文）</strong><pre>${esc(a.body)}</pre></div>`).join("");
    const peers = DATA.cards.filter(x=>x.collection===c.collection);
    const i = peers.findIndex(x=>x.id===c.id);
    const nav = `<div>${i>0?`<button onclick="jump('${peers[i-1].id}')">上一篇</button>`:""}
      ${i<peers.length-1?`<button onclick="jump('${peers[i+1].id}')">下一篇</button>`:""}</div>`;
    const body = openId===c.id ? `<pre>${esc(c.body)}</pre>${supps}${nav}` : "";
    const snip = q && openId!==c.id ? `<div class="snippet">${snippetOf(c,q)}</div>` : "";
    return `<div class="card" id="card-${esc(c.id)}"><strong>${esc(c.title)}</strong>
      <div>${esc(c.subtitle||"")}</div>${tags}${snip}
      <button onclick="toggleOpen('${c.id}')">${openId===c.id?"收起":"展開全文"}</button>${body}</div>`;
  }).join("") || "<p>無命中。</p>";
}
function toggle(id){active = active===id?null:id;render();}
function toggleOpen(id){openId = openId===id?null:id;render();}
function jump(id){openId=id;render();const el=document.getElementById("card-"+id); if(el) el.scrollIntoView();}
/* ---- .nov import in browser: same card-building rules as the Python tool,
        with the collection configuration fixed when this file was produced ---- */
function buildCards(data, cfg){
  const statuses = {}; (data.statuses||[]).forEach(s=>statuses[s.code]=s.title||"");
  const placement = {}, sections = [];
  function walk(section, bookTitle, path, order){
    const here = path.concat([section.title||""]), hereOrder = order.concat([section.ranking||0]);
    const sceneCodes = (section.section_scenes||[]).map(s=>s.code);
    sections.push({code:section.code,title:section.title||"",book_title:bookTitle,path:here,order:hereOrder,scene_codes:sceneCodes});
    (section.section_scenes||[]).forEach(sc=>{ placement[sc.code]={book_title:bookTitle,section_path:here,order:hereOrder.concat([sc.ranking||0])}; });
    (section.sections||[]).slice().sort((a,b)=>(a.ranking||0)-(b.ranking||0)).forEach(ch=>walk(ch,bookTitle,here,hereOrder));
  }
  (data.books||[]).slice().sort((a,b)=>(a.ranking||0)-(b.ranking||0)).forEach(b=>
    (b.sections||[]).slice().sort((a,b2)=>(a.ranking||0)-(b2.ranking||0)).forEach(s=>walk(s,b.title||"",[],[b.ranking||0])));
  const cards = [];
  const markers = ((cfg.exclude||{}).markers)||[], fields = ((cfg.exclude||{}).match_fields)||["title","status","subtitle"];
  function add(card, coll){
    if(markers.some(m=>m && fields.some(f=>String(card[f]||"").includes(m)))) return;
    const skipEmpty = coll.skip_empty!==undefined ? coll.skip_empty : ((cfg.exclude||{}).skip_empty!==false);
    if(skipEmpty && !(card.body.trim()||card.subtitle.trim())) return;
    cards.push(card);
  }
  function mk(id,collection,kind,title,subtitle,body,status,order,source,extras){
    return {id,collection,kind,title:title||"",subtitle:subtitle||"",body:body||"",status:status||"",order,source,extras:extras||{}};
  }
  cfg.collections.forEach(coll=>{
    const src = coll.source||{};
    if(src.zone==="plot"){
      const wanted = src.categories||"*", skip = new Set(src.exclude_categories||[]);
      (data.categories||[]).slice().sort((a,b)=>(a.ranking||0)-(b.ranking||0)).forEach(cat=>{
        if(wanted!=="*" && !wanted.includes(cat.title) && !wanted.includes(cat.code)) return;
        if(skip.has(cat.title)||skip.has(cat.code)) return;
        (cat.items||[]).slice().sort((a,b)=>(a.ranking||0)-(b.ranking||0)).forEach(item=>{
          const extras={};
          if(item.item_names) extras.names=item.item_names.slice().sort((a,b)=>(a.ranking||0)-(b.ranking||0)).map(n=>n.name||"");
          if(item.item_notes) extras.notes=item.item_notes.slice().sort((a,b)=>(a.ranking||0)-(b.ranking||0)).map(n=>n.text||"");
          add(mk("plot:item:"+item.code,coll.id,"plot-item",item.title,item.synopsis,item.text,
            statuses[item.status]||item.status||"",[cat.ranking||0,item.ranking||0],
            {zone:"plot",category:cat.title||""},extras),coll);
        });
      });
    } else if(src.zone==="write"){
      (data.scenes||[]).slice().sort((a,b)=>(a.ranking||0)-(b.ranking||0)).forEach(scene=>{
        const place = placement[scene.code];
        if(src.only_in_organize && !place) return;
        if(src.not_in_organize && place) return;
        const extras={};
        if(scene.scene_notes) extras.notes=scene.scene_notes.slice().sort((a,b)=>(a.ranking||0)-(b.ranking||0)).map(n=>n.text||"");
        const source={zone:"write"}; if(place){source.book=place.book_title;source.section_path=place.section_path;}
        add(mk("write:scene:"+scene.code,coll.id,"scene",scene.title,scene.synopsis,scene.text,
          statuses[scene.status]||scene.status||"",place?place.order:[scene.ranking||0],source,extras),coll);
      });
    } else if(src.zone==="organize"){
      sections.forEach(section=>{
        if(src.sections_without_scenes && section.scene_codes.length) return;
        if(src.sections_with_scenes && !section.scene_codes.length) return;
        const coll2 = Object.assign({},coll); if(coll2.skip_empty===undefined) coll2.skip_empty=false;
        add(mk("organize:section:"+section.code,coll.id,"section",section.title,
          section.path.slice(0,-1).join(" / "),"","",section.order,
          {zone:"organize",book:section.book_title,section_path:section.path}),coll2);
      });
    }
  });
  return dedupe(cards, cfg);
}
function dedupe(cards, cfg){
  const dup = cfg.duplicates||{}, strategy = dup.strategy||"keep-both";
  if(strategy==="keep-both") return cards;
  const groups = {};
  cards.forEach(c=>{ const k=c.collection+"|"+(dup.key==="id"?c.id:c.title.trim()); (groups[k]=groups[k]||[]).push(c); });
  const out=[];
  Object.keys(groups).sort().forEach(k=>{
    const g=groups[k].slice().sort((a,b)=>JSON.stringify(a.order)<JSON.stringify(b.order)?-1:1);
    if(g.length===1||strategy==="pick-first") out.push(g[0]);
    else if(strategy==="pick-last"||strategy==="latest") out.push(g[g.length-1]);
    else if(strategy==="merge"){ const m=Object.assign({},g[0]); const bodies=[];
      g.forEach(c=>{ if(c.body&&!bodies.includes(c.body)) bodies.push(c.body); });
      m.body=bodies.join("\\n\\n"); m.merged_from=g.map(c=>c.id); out.push(m); }
    else out.push(g[0]);
  });
  return out;
}
function applyPlacements(){
  const pl={}; DATA.annotations.forEach(a=>{ if(a.kind==="placement"&&a.collection) pl[a.target_id]=a.collection; });
  DATA.cards.forEach(c=>{ if(pl[c.id]) c.collection=pl[c.id]; });
}
function setStatus(msg){ document.getElementById("status").textContent = msg; }
document.getElementById("novFile").addEventListener("change", ev=>{
  const f=ev.target.files[0]; if(!f) return;
  f.text().then(text=>{
    let data; try{ data=JSON.parse(text); }catch(e){ setStatus("匯入失敗：不是有效的 .nov 備份檔。"); return; }
    if(!data || !data.categories){ setStatus("匯入失敗：找不到 categories，請確認是 Novelist 備份檔。"); return; }
    const cards = buildCards(data, CONFIG);
    cards.sort((a,b)=> a.collection<b.collection?-1:a.collection>b.collection?1:(JSON.stringify(a.order)<JSON.stringify(b.order)?-1:1));
    DATA = {project:{id:data.code||"",title:data.title||"",description:data.description||""},
            collections:CONFIG.collections.map(c=>({id:c.id,name:c.name||c.id})),
            cards:cards, annotations:DATA.annotations, config:CONFIG};
    applyPlacements(); saveLocal(); active=null; openId=null; render();
    setStatus("已更新資料："+cards.length+" 張卡片（分類設定沿用產出時定好的設定，標記／補充保留）。");
  });
});
document.getElementById("annFile").addEventListener("change", ev=>{
  const f=ev.target.files[0]; if(!f) return;
  f.text().then(text=>{
    let doc; try{ doc=JSON.parse(text); }catch(e){ setStatus("匯入失敗：標記檔不是有效 JSON。"); return; }
    if(doc.format!=="novelist-query-annotations"){ setStatus("匯入失敗：不是標記／補充包格式。"); return; }
    const byId={}; DATA.annotations.forEach(a=>byId[a.id]=a);
    let added=0, updated=0;
    (doc.annotations||[]).forEach(a=>{
      if(!byId[a.id]){ byId[a.id]=a; added++; }
      else if((a.updated_at||"")>(byId[a.id].updated_at||"")){ byId[a.id]=a; updated++; }
    });
    DATA.annotations = Object.values(byId).sort((a,b)=>a.id<b.id?-1:1);
    applyPlacements(); saveLocal(); render();
    setStatus("標記／補充包已匯入：新增 "+added+"、更新 "+updated+"。");
  });
});
function exportAnnotations(){
  const doc={format:"novelist-query-annotations",format_version:1,
    project_id:DATA.project.id||"",
    annotations:DATA.annotations.slice().sort((a,b)=>a.id<b.id?-1:1)};
  const blob=new Blob([JSON.stringify(doc,null,2)+"\\n"],{type:"application/json"});
  const a=document.createElement("a"); a.href=URL.createObjectURL(blob);
  a.download="annotations.json"; a.click(); URL.revokeObjectURL(a.href);
}
document.getElementById("q").addEventListener("input",render);
applyPlacements(); render();
</script></body></html>
"""


def build_viewer(library, annotations=None, config=None):
    cfg = config or json.loads(json.dumps(DEFAULT_CONFIG))
    data = {
        "project": library.get("project", {}),
        "collections": library["collections"],
        "cards": library["cards"],
        "annotations": (annotations or {}).get("annotations", []),
        "config": cfg,
    }
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    title = html.escape(library["project"].get("title") or "Novelist 查詢")
    return VIEWER_TEMPLATE.replace("__TITLE__", title).replace("__DATA__", payload)


# ---------------------------------------------------------------- CLI

def load_config(path):
    if not path:
        return json.loads(json.dumps(DEFAULT_CONFIG))
    cfg = load_json(path)
    for key, value in DEFAULT_CONFIG.items():
        cfg.setdefault(key, value)
    return cfg


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("import", help="匯入 .nov 備份成 library JSON")
    p.add_argument("nov")
    p.add_argument("--config")
    p.add_argument("--existing", help="既有 library JSON，做增量比對")
    p.add_argument("--out", required=True)

    p = sub.add_parser("search", help="關鍵字搜尋")
    p.add_argument("library")
    p.add_argument("keyword")
    p.add_argument("--annotations")
    p.add_argument("--context", type=int, default=40)

    p = sub.add_parser("show", help="顯示卡片全文與上下篇")
    p.add_argument("library")
    p.add_argument("card_id")
    p.add_argument("--annotations")

    p = sub.add_parser("annotate", help="新增標記／補充／歸位")
    p.add_argument("annotations")
    p.add_argument("--target", required=True)
    p.add_argument("--kind", required=True,
                   choices=["tag", "note", "supplement", "placement"])
    p.add_argument("--body", default="")
    p.add_argument("--collection", help="placement 用：目標分類 id")
    p.add_argument("--author", default="")
    p.add_argument("--id", help="指定 id（修訂既有標記時用）")
    p.add_argument("--project-id", default="")
    p.add_argument("--now", help="時間戳（測試或重現用），預設現在 UTC")

    p = sub.add_parser("annotations-merge", help="合併兩份標記檔")
    p.add_argument("a")
    p.add_argument("b")
    p.add_argument("--out", required=True)
    p.add_argument("--on-conflict", default="newer",
                   choices=["newer", "keep-both", "fail"])

    p = sub.add_parser("annotations-export", help="正規化匯出標記檔")
    p.add_argument("annotations")
    p.add_argument("--out", required=True)

    p = sub.add_parser("viewer", help="產生單檔 HTML 離線查詢工具")
    p.add_argument("library")
    p.add_argument("--annotations")
    p.add_argument("--config", help="分類設定，內嵌進離線版供日後匯入新備份")
    p.add_argument("--out", required=True)

    p = sub.add_parser("offline", help="匯入 .nov 直接產出單檔 HTML 離線查詢工具")
    p.add_argument("nov")
    p.add_argument("--config")
    p.add_argument("--annotations")
    p.add_argument("--out", required=True)

    args = parser.parse_args(argv)

    if args.cmd == "import":
        existing = load_json(args.existing) if args.existing else None
        library, report = import_nov(args.nov, load_config(args.config), existing)
        write_canonical(args.out, library)
        print(json.dumps({"cards": len(library["cards"]),
                          "relations": len(library["relations"]),
                          "added": len(report["added"]),
                          "changed": len(report["changed"]),
                          "unchanged": len(report["unchanged"]),
                          "removed": len(report["removed"])},
                         ensure_ascii=False))
    elif args.cmd == "search":
        library = load_json(args.library)
        if args.annotations:
            library = apply_placements(library, load_json(args.annotations))
        print(json.dumps(search(library, args.keyword, args.context),
                         ensure_ascii=False, indent=2))
    elif args.cmd == "show":
        library = load_json(args.library)
        anns = load_json(args.annotations) if args.annotations else None
        if anns:
            library = apply_placements(library, anns)
        result = neighbors(library, args.card_id)
        if anns:
            result["annotations"] = [a for a in anns.get("annotations", [])
                                     if a["target_id"] == args.card_id]
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.cmd == "annotate":
        path = Path(args.annotations)
        doc = load_json(path) if path.exists() else empty_annotations(args.project_id)
        if args.project_id:
            doc["project_id"] = args.project_id
        stamp = args.now or now_iso()
        ann_id = args.id or annotation_id(args.target, args.kind,
                                          args.body or args.collection or "")
        old = next((a for a in doc["annotations"] if a["id"] == ann_id), None)
        ann = {"id": ann_id, "target_id": args.target, "kind": args.kind,
               "body": args.body, "author": args.author,
               "created_at": old["created_at"] if old else stamp,
               "updated_at": stamp}
        if args.kind == "placement":
            if not args.collection:
                raise SystemExit("placement 需要 --collection")
            ann["collection"] = args.collection
        doc["annotations"] = [a for a in doc["annotations"] if a["id"] != ann_id]
        doc["annotations"].append(ann)
        write_canonical(path, normalize_annotations(doc))
        print(ann_id)
    elif args.cmd == "annotations-merge":
        merged, conflicts = merge_annotations(
            load_json(args.a), load_json(args.b), args.on_conflict)
        write_canonical(args.out, merged)
        print(json.dumps({"annotations": len(merged["annotations"]),
                          "conflicts": conflicts}, ensure_ascii=False))
    elif args.cmd == "annotations-export":
        write_canonical(args.out, normalize_annotations(load_json(args.annotations)))
        print(args.out)
    elif args.cmd == "viewer":
        library = load_json(args.library)
        anns = load_json(args.annotations) if args.annotations else None
        if anns:
            library = apply_placements(library, anns)
        Path(args.out).write_text(
            build_viewer(library, anns, load_config(args.config)),
            encoding="utf-8")
        print(args.out)
    elif args.cmd == "offline":
        cfg = load_config(args.config)
        library, _report = import_nov(args.nov, cfg)
        anns = load_json(args.annotations) if args.annotations else None
        if anns:
            library = apply_placements(library, anns)
        Path(args.out).write_text(build_viewer(library, anns, cfg),
                                  encoding="utf-8")
        print(json.dumps({"out": args.out, "cards": len(library["cards"])},
                         ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
