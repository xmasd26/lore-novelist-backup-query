# 交換格式規格（Exchange Format）

本文件定義兩個公開 JSON 格式，讓標記與補充能在不同 AI 工具之間
匯出、匯入並沿用。任何實作只要照本規格讀寫，產出的檔案即可互通。

## 1. Library 格式（匯入結果）

```json
{
  "format": "novelist-query-library",
  "format_version": 1,
  "project": {"id": "<備份檔的 code>", "title": "...", "description": "..."},
  "collections": [{"id": "settings", "name": "設定卡"}],
  "cards": [ ... ],
  "relations": [ ... ]
}
```

### Card

| 欄位 | 說明 |
|---|---|
| `id` | 穩定 id，格式 `<zone>:<kind>:<備份檔內的 code>`，例如 `plot:item:abc123`、`write:scene:def456`、`organize:section:ghi789`。id 只取決於備份檔內容，不隨匯入順序或工具改變。 |
| `collection` | 使用者自訂分類 id（見 configuration.md）。手動歸位標記可覆寫此值。 |
| `kind` | `plot-item` / `scene` / `section` |
| `title` / `subtitle` / `body` / `status` | 原始資料。subtitle 對應備份檔的 synopsis。 |
| `order` | 排序鍵（整數陣列）：plot 為分類與卡片的 ranking；write 為 organize 結構中的路徑 ranking。 |
| `source` | 來源資訊：zone、分類名、書名、章節路徑等。 |
| `extras` | 別名（names）、筆記（notes）等附加原始資料。 |
| `fingerprint` | 內容指紋，見第 3 節。增量匯入以此判斷新增／更正／未變。 |
| `merged_from` | 僅重複策略為 `merge` 時出現，列出被合併的 card id。 |

### Relation

`{"id", "type", "from", "to", "label"}`，type 為
`scene-item`（場景引用元素）、`item-relationship`（元素間關係，
另有 `relevant` 布林值）、`section-scene`（章節結構包含場景）。
from / to 皆為 card id。關聯是否匯入由使用者設定決定。

## 2. Annotations 格式（標記與補充層）

標記與補充是原文外的一層，永遠不寫進 library。

```json
{
  "format": "novelist-query-annotations",
  "format_version": 1,
  "project_id": "<備份檔的 code>",
  "annotations": [
    {
      "id": "ann-<16 碼十六進位>",
      "target_id": "plot:item:abc123",
      "kind": "supplement",
      "body": "補充文字",
      "author": "AI",
      "created_at": "2027-01-01T00:00:00Z",
      "updated_at": "2027-01-01T00:00:00Z",
      "fingerprint": "<sha256>"
    }
  ]
}
```

- `kind`：`tag`（標籤）、`note`（註記）、`supplement`（AI 串聯補充）、
  `placement`（手動歸位，另有 `collection` 欄位指定目標分類）。
- `id`：預設由內容決定，
  `ann-` + sha256(`target_id + "\n" + kind + "\n" + body 去頭尾空白`) 的前 16 碼。
  同一目標、同一種類、同一內容在任何工具都會得到同一 id。
  修訂既有標記時沿用原 id、更新 `updated_at`。
- `created_at` / `updated_at`：UTC ISO 8601（`YYYY-MM-DDTHH:MM:SSZ`）。
- `project_id`：不同 project 的標記檔禁止合併，避免跨書混用。

## 3. 指紋

指紋 = sha256(正規化 JSON)，正規化方式：key 排序、無多餘空白、
UTF-8、非 ASCII 字元不跳脫。

- Card 指紋涵蓋 `kind/title/subtitle/body/status/extras`，
  不含排序與分類：卡片搬移位置不算內容更正。
- Annotation 指紋涵蓋除 `fingerprint` 本身以外的所有欄位。

## 4. 正規化匯出（byte-identical 規則）

匯出時必須：

1. annotations 依 `id` 排序；
2. 所有物件 key 排序；
3. 以 2 空格縮排、UTF-8、非 ASCII 不跳脫輸出，檔尾一個換行；
4. 不加入匯出時間等每次不同的欄位。

因此：無相異處時，AI1 匯出 → AI2 匯入再匯出 → AI3 匯入，
檔案逐位元組相同。

## 5. 合併與衝突規則

合併兩份 annotations 時，依 `id` 對齊：

- 只有一邊有 → 直接納入。
- 兩邊都有且指紋相同 → 視為同一筆，不產生衝突。
- 兩邊都有但指紋不同 → 衝突，依策略處理：
  - `newer`（預設）：`updated_at` 較新者勝；時間相同時以指紋
    字典序較大者勝，確保任何工具合併結果一致。
  - `keep-both`：兩筆都保留，後到的一筆 id 改為
    `<原 id>-<其指紋前 8 碼>`。
  - `fail`：中止合併並回報衝突 id，由使用者決定。

## 6. 增量匯入

以既有 library 比對新備份：card id 相同且指紋相同 = 未變；
指紋不同 = 更正；新 id = 新增；消失的 id = 移除。
annotations 檔不參與匯入、不被改寫，標記與手動歸位因此保留。
