import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skill/horrd-assets/scripts"))

import _horrd as h
from dcc_mcp_core.asset_import import AssetDescriptor


def glb(data):
    payload = json.dumps(data).encode()
    payload += b" " * (-len(payload) % 4)
    return (b"glTF\x02\x00\x00\x00" + (20 + len(payload)).to_bytes(4, "little")
            + len(payload).to_bytes(4, "little") + b"JSON" + payload)


def model(data):
    return {"id": "plant", "provider": "horrd", "kind": "Model", "title": "Pothos",
            "license": "CC0-1.0", "files": {"GLB": {
                "url": "https://horrd.com/assets/files/plant-model.glb",
                "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            }}}


SAMPLE = glb({"asset": {"version": "2.0"}})


class HorrdTests(unittest.TestCase):
    def test_catalog(self):
        item = dict(model(SAMPLE), files=["GLB"])
        items = [item, dict(item, provider="other"), dict(item, license="CC-BY"), dict(item, files=[])]
        with patch.object(h, "_json", return_value={"items": items}) as get:
            found = h.search("hanging pothos")
            self.assertEqual(len(found), 1)
            self.assertEqual(found[0]["source_url"], "https://horrd.com/asset/plant")
            self.assertIn("q=hanging+pothos", get.call_args.args[0])

    def test_untrusted_ids(self):
        for value in ("../bad", "//example.org", "", "a%20b"):
            with self.assertRaises(ValueError):
                h.inspect_model(value)

    def test_wrong_model(self):
        for change in ({"provider": "another"}, {"id": "flower"}, {"license": "CC-BY"}, {"files": {}}):
            with patch.object(h, "_json", return_value=dict(model(SAMPLE), **change)), self.assertRaises(ValueError):
                h.inspect_model("plant")

    def test_file_guards(self):
        for change in ({"url": "https://other.invalid/plant.glb"}, {"bytes": 1 + h.MAX_GLB}, {"sha256": ""}):
            item = model(SAMPLE)
            item["files"]["GLB"].update(change)
            with patch.object(h, "_json", return_value=item), self.assertRaises(ValueError):
                h.inspect_model("plant")

    def test_download_descriptor(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(h, "_json", return_value=model(SAMPLE)):
            for _ in range(2):
                with patch.object(h, "_open", return_value=io.BytesIO(SAMPLE)):
                    result = h.download("plant", folder)
                AssetDescriptor.from_dict(result).validate()
                self.assertEqual(result["attribution"]["license_spdx"], "CC0-1.0")
                self.assertEqual(result["unit_hint"], "meter")
                self.assertEqual(Path(result["variants"][0]["local_path"]).read_bytes(), SAMPLE)
            self.assertEqual(len(list(Path(folder).glob("*.glb"))), 2)

    def test_partial_cleanup(self):
        external = glb({"buffers": [{"uri": "other.bin"}]})
        for content, reference in ((SAMPLE[:-1], SAMPLE), (SAMPLE + b"x", SAMPLE), (SAMPLE[:-1] + b"x", SAMPLE),
                                   (external, external), (b"x" * 32, b"x" * 32)):
            with tempfile.TemporaryDirectory() as folder, patch.object(h, "_json", return_value=model(reference)):
                with patch.object(h, "_open", return_value=io.BytesIO(content)), self.assertRaises(ValueError):
                    h.download("plant", folder)
                self.assertEqual(list(Path(folder).iterdir()), [])

    def test_quota(self):
        with patch.object(h, "build_opener") as opener, self.assertRaisesRegex(ValueError, "quota"):
            opener.return_value.open.side_effect = HTTPError(h.BASE, 429, "quota", {}, None)
            h.search("chair")


    def test_tool_envelopes(self):
        import get_horrd_model
        import search_horrd_models
        import download_horrd_model
        with patch.object(h, "_json", return_value={"items": [model(SAMPLE)]}):
            result = search_horrd_models.main(query="plant")
            self.assertTrue(result["success"], result)
            self.assertEqual(result["context"]["models"][0]["model_id"], "plant")
        with patch.object(h, "_json", return_value=model(SAMPLE)):
            self.assertEqual(get_horrd_model.main(model_id="plant")["context"]["model"]["bytes"], len(SAMPLE))
            with tempfile.TemporaryDirectory() as folder, patch.object(h, "_open", return_value=io.BytesIO(SAMPLE)):
                result = download_horrd_model.main(model_id="plant", output_dir=folder)
                AssetDescriptor.from_dict(result["context"]["asset_descriptor"]).validate()


if __name__ == "__main__":
    unittest.main()
