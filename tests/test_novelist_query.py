import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "novelist-backup-query" / "scripts"))
import novelist_query as nq  # noqa: E402

ASSETS = ROOT / "novelist-backup-query" / "assets"


def load_example():
    cfg = nq.load_config(str(ASSETS / "example-config.json"))
    library, _ = nq.import_nov(str(ASSETS / "example.nov"), cfg)
    return cfg, library


class ImportTest(unittest.TestCase):
    def test_classification(self):
        _, library = load_example()
        by_collection = {}
        for card in library["cards"]:
            by_collection.setdefault(card["collection"], []).append(card["title"])
        self.assertEqual(by_collection["settings"], ["林霧", "陳潮", "霧港圖書館"])
        self.assertEqual(by_collection["chapters"], ["第一章 夜班", "第二章 銅門"])
        self.assertEqual(by_collection["other"], ["作者的話"])

    def test_excluded_and_empty_skipped(self):
        _, library = load_example()
        titles = [c["title"] for c in library["cards"]]
        self.assertNotIn("NG 廢稿片段", titles)
        self.assertNotIn("空殼章節", titles)

    def test_relations(self):
        _, library = load_example()
        types = {r["type"] for r in library["relations"]}
        self.assertEqual(types, {"scene-item", "item-relationship", "section-scene"})

    def test_search_counts_and_snippet(self):
        _, library = load_example()
        result = nq.search(library, "銅鑰匙")
        self.assertEqual(result["counts"],
                         {"settings": 2, "chapters": 1, "other": 0})
        for hit in result["hits"]:
            self.assertIn("銅鑰匙", hit["snippet"])

    def test_neighbors(self):
        _, library = load_example()
        result = nq.neighbors(library, "write:scene:scene001")
        self.assertIsNone(result["previous"])
        self.assertEqual(result["next"], "write:scene:scene002")

    def test_incremental(self):
        cfg, library = load_example()
        _, report = nq.import_nov(str(ASSETS / "example.nov"), cfg, library)
        self.assertEqual(report["added"], [])
        self.assertEqual(report["changed"], [])
        self.assertEqual(len(report["unchanged"]), len(library["cards"]))


class DuplicateTest(unittest.TestCase):
    def cards(self):
        base = {"collection": "settings", "kind": "plot-item", "title": "同名卡",
                "subtitle": "", "status": "", "extras": {}}
        a = dict(base, id="plot:item:a", body="第一版內容", order=[0])
        b = dict(base, id="plot:item:b", body="第二版內容", order=[1])
        for c in (a, b):
            c["fingerprint"] = nq.card_fingerprint(c)
        return [a, b]

    def run_strategy(self, strategy):
        cfg = {"duplicates": {"key": "title", "strategy": strategy}}
        return nq.dedupe(self.cards(), cfg, {})

    def test_strategies(self):
        self.assertEqual(len(self.run_strategy("keep-both")), 2)
        self.assertEqual(self.run_strategy("pick-first")[0]["body"], "第一版內容")
        self.assertEqual(self.run_strategy("pick-last")[0]["body"], "第二版內容")
        merged = self.run_strategy("merge")[0]
        self.assertIn("第一版內容", merged["body"])
        self.assertIn("第二版內容", merged["body"])
        self.assertEqual(merged["merged_from"], ["plot:item:a", "plot:item:b"])
        self.assertEqual(self.run_strategy("latest")[0]["body"], "第二版內容")


class AnnotationTest(unittest.TestCase):
    def doc(self, body="銅鑰匙與銅門是同一組線索。", stamp="2027-01-01T00:00:00Z"):
        ann = {"id": nq.annotation_id("plot:item:item001", "supplement", body),
               "target_id": "plot:item:item001", "kind": "supplement",
               "body": body, "author": "AI", "created_at": stamp,
               "updated_at": stamp}
        return nq.normalize_annotations(
            {"format": nq.ANNOTATION_FORMAT, "format_version": 1,
             "project_id": "demo0001", "annotations": [ann]})

    def test_round_trip_byte_identical(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = Path(tmp) / "a.json"
            second = Path(tmp) / "b.json"
            nq.write_canonical(first, self.doc())
            # Re-import and re-export: bytes must not change.
            nq.write_canonical(second, nq.normalize_annotations(
                json.loads(first.read_text(encoding="utf-8"))))
            self.assertEqual(first.read_bytes(), second.read_bytes())

    def test_merge_no_diff_is_identical(self):
        doc = self.doc()
        merged, conflicts = nq.merge_annotations(doc, copy.deepcopy(doc))
        self.assertEqual(conflicts, [])
        self.assertEqual(nq.canonical(merged), nq.canonical(doc))

    def test_merge_conflict_newer_and_keep_both(self):
        older = self.doc(stamp="2027-01-01T00:00:00Z")
        newer = copy.deepcopy(older)
        newer["annotations"][0]["body"] = "改過的補充。"
        newer["annotations"][0]["updated_at"] = "2027-01-02T00:00:00Z"
        newer = nq.normalize_annotations(newer)
        merged, conflicts = nq.merge_annotations(older, newer, "newer")
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(merged["annotations"][0]["body"], "改過的補充。")
        both, _ = nq.merge_annotations(older, newer, "keep-both")
        self.assertEqual(len(both["annotations"]), 2)
        with self.assertRaises(SystemExit):
            nq.merge_annotations(older, newer, "fail")

    def test_placement_override(self):
        _, library = load_example()
        ann = {"id": "ann-x", "target_id": "write:scene:scene003",
               "kind": "placement", "body": "", "collection": "chapters",
               "author": "", "created_at": "2027-01-01T00:00:00Z",
               "updated_at": "2027-01-01T00:00:00Z"}
        doc = nq.normalize_annotations({"project_id": "demo0001",
                                        "annotations": [ann]})
        library = nq.apply_placements(library, doc)
        card = next(c for c in library["cards"]
                    if c["id"] == "write:scene:scene003")
        self.assertEqual(card["collection"], "chapters")


class ViewerTest(unittest.TestCase):
    def test_viewer_layers_and_no_external_refs(self):
        _, library = load_example()
        ann = {"id": "ann-y", "target_id": "plot:item:item001",
               "kind": "supplement", "body": "補充說明範例", "author": "AI",
               "created_at": "2027-01-01T00:00:00Z",
               "updated_at": "2027-01-01T00:00:00Z"}
        doc = nq.normalize_annotations({"project_id": "demo0001",
                                        "annotations": [ann]})
        page = nq.build_viewer(library, doc)
        self.assertIn("補充層（非原文）", page)
        self.assertIn("補充說明範例", page)
        self.assertNotIn("http://", page)
        self.assertNotIn("https://", page)


class OfflineTest(unittest.TestCase):
    def test_offline_embeds_config_and_import_ui(self):
        cfg, library = load_example()
        page = nq.build_viewer(library, None, cfg)
        self.assertIn("匯入新備份", page)
        self.assertIn("匯入標記／補充包", page)
        self.assertIn("buildCards", page)
        self.assertIn("localStorage", page)
        # embedded config carries the collection names decided at AI layer
        for coll in cfg["collections"]:
            self.assertIn(coll["name"], page)

    def test_apk_template_present_and_offline(self):
        base = Path(__file__).resolve().parent.parent / "novelist-backup-query"
        manifest = (base / "assets/android/app/src/main/AndroidManifest.xml").read_text(encoding="utf-8")
        self.assertNotIn("INTERNET", manifest)
        self.assertIn('android:allowBackup="false"', manifest)
        self.assertTrue((base / "assets/android/build-apk.sh").exists())
        spec = (base / "references/apk-packaging.md").read_text(encoding="utf-8")
        self.assertIn("iOS 不做", spec)


if __name__ == "__main__":
    unittest.main()
