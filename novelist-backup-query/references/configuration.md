# 設定檔格式（Configuration）

分類、關聯、排除與重複處理全部由使用者自訂，沒有寫死的規則。
範例見 `assets/example-config.json`。

```json
{
  "collections": [
    {"id": "settings", "name": "設定卡",
     "source": {"zone": "plot", "categories": "*"}},
    {"id": "chapters", "name": "章節",
     "source": {"zone": "write", "only_in_organize": true}},
    {"id": "other", "name": "其他頁面",
     "source": {"zone": "write", "not_in_organize": true}}
  ],
  "relations": {"scene_items": true, "item_relationships": true,
                "section_scenes": true},
  "exclude": {"markers": [], "match_fields": ["title", "status", "subtitle"],
              "skip_empty": true},
  "duplicates": {"key": "title", "strategy": "keep-both"}
}
```

## collections

每個分類：`id`（英數與連字號）、`name`（顯示名稱，任意語言）、
`source`（資料來源）。三個 zone 對應 Novelist 的三個分區：

- `plot`：元素卡。`categories` 為 `"*"`（全部）或分類標題／code 的
  陣列；`exclude_categories` 可再排除特定分類。
  例：把「人物」「地點」各自成一類，其餘合成一類，都可以。
- `write`：場景／章節正文。`only_in_organize: true` 只收已排進
  章節結構的場景；`not_in_organize: true` 只收未排入的
  （前言、附錄、作者的話等非正文頁通常在這裡，但歸哪類由你決定）。
- `organize`：章節結構本身。`sections_without_scenes: true`
  只收沒有場景的結構節點；`sections_with_scenes: true` 相反。

同一張卡可以被多個分類收錄（在不同分類各出現一次），
也可以完全不收。分類順序即顯示順序。

單一分類可加 `"skip_empty": false` 覆寫全域的空殼跳過設定
（organize 分類預設不跳過空節點）。

## relations

三種關聯各可開關：`scene_items`（場景引用哪些元素）、
`item_relationships`（元素間關係與說明）、
`section_scenes`（章節結構包含哪些場景）。

## exclude

- `markers`：排除標記字樣陣列，例如你慣用的廢稿標記。
  任一 `match_fields` 欄位包含該字樣即排除。預設為空，不預設
  任何人的標記習慣。
- `match_fields`：比對欄位，可選 `title` / `status` / `subtitle` / `body`。
- `skip_empty`：跳過正文與副標皆空的空殼卡／章節，預設 true。

## duplicates

重複判定：同一分類內 `key` 相同（`title` 或 `id`）視為重複。
策略四選一（外加預設的並存）：

- `pick-first`：二取一，保留排序在前者。
- `pick-last`：二取一，保留排序在後者。
- `merge`：二者合併，正文串接並記錄 `merged_from`。
- `latest`：最新者刷為定稿——與既有 library 比對，
  本次匯入有更正的那份成為定稿。
- `keep-both`（預設）：二者並存。要並存到不同分類，
  就在 collections 定義兩個來源範圍不同的分類分別收錄。
