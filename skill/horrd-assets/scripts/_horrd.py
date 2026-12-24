"""Horrd-owned CC0 models only. The host adapter handles scene import."""

import hashlib
import json
import re
import tempfile
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from dcc_mcp_core.asset_import import (
    AssetAttribution, AssetDescriptor, AssetFileVariant, AssetFormat, UnitHint,
)

BASE = "https://horrd.com"
MAX_GLB = 128 * 1024 * 1024
ID = re.compile(r"[A-Za-z0-9_-]{1,160}")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _open(path, timeout=15):
    request = Request(BASE + path, headers={"User-Agent": "dcc-asset-horrd/0.1.1"})
    try:
        return build_opener(NoRedirect).open(request, timeout=timeout)
    except HTTPError as exc:
        exc.close()
        if exc.code == 429:
            raise ValueError("Horrd rate limit reached. Check https://horrd.com/v1/quota before retrying.") from exc
        raise ValueError(f"Horrd responded with HTTP {exc.code}.") from exc


def _json(path):
    with _open(path) as response:
        data = response.read(2_000_001)
    if len(data) > 2_000_000:
        raise ValueError("Oversized Horrd catalog response.")
    return json.loads(data)


def _supported(record):
    return (record.get("provider") == "horrd" and record.get("kind") == "Model"
            and record.get("license") == "CC0-1.0" and "GLB" in record.get("files", [])
            and ID.fullmatch(record.get("id", "")))


def _summary(record):
    ident = record["id"]
    return {"model_id": ident, "title": record["title"], "license_spdx": "CC0-1.0",
            "source_url": f"{BASE}/asset/{ident}", "preview_url": f"{BASE}/assets/files/{ident}-preview.png"}


def search(query, limit=10):
    if not query.strip() or len(query) > 200:
        raise ValueError("Use a search term of 1 to 200 characters.")
    if not 1 <= limit <= 50:
        raise ValueError("limit must be between 1 and 50.")
    params = urlencode({"provider": "horrd", "kind": "Model", "q": query.strip(), "limit": limit})
    items = _json("/v1/assets?" + params)["items"]
    return [_summary(item) for item in items[:limit] if _supported(item)]


def inspect_model(model_id):
    if not ID.fullmatch(model_id):
        raise ValueError("Invalid Horrd model ID.")
    item = _json("/v1/assets/" + model_id)
    if not _supported(item) or item["id"] != model_id:
        raise ValueError("Expected a matching Horrd CC0 model with a GLB file.")
    glb = item["files"]["GLB"]
    if glb.get("url") != f"{BASE}/assets/files/{model_id}-model.glb":
        raise ValueError("Unexpected GLB URL.")
    if not re.fullmatch("[0-9a-f]{64}", glb.get("sha256", "")):
        raise ValueError("Missing or invalid GLB checksum.")
    if type(glb.get("bytes")) is not int or not 20 <= glb["bytes"] <= MAX_GLB:
        raise ValueError("Invalid GLB size or over the 128 MiB limit.")
    return dict(_summary(item), bytes=glb["bytes"], sha256=glb["sha256"])


def _verify_glb(stream, size):
    stream.seek(0)
    header = stream.read(20)
    if (header[:8] != b"glTF\x02\x00\x00\x00" or header[16:20] != b"JSON"
            or int.from_bytes(header[8:12], "little") != size):
        raise ValueError("Invalid GLB header.")
    length = int.from_bytes(header[12:16], "little")
    if not 0 < length <= min(size - 20, 16 * 1024 * 1024):
        raise ValueError("Invalid or oversized GLB manifest.")
    doc = json.loads(stream.read(length))
    if any("uri" in part for kind in ("buffers", "images") for part in doc.get(kind, [])):
        raise ValueError("Only embedded buffers and images are supported.")


def download(model_id, output_dir):
    directory = Path(output_dir).expanduser().resolve(strict=True)
    if not directory.is_dir() or not output_dir:
        raise ValueError("Choose an existing output directory.")
    info = inspect_model(model_id)
    with tempfile.NamedTemporaryFile(prefix="horrd-", suffix=".glb", dir=str(directory), delete=False) as stream:
        path = Path(stream.name)
        try:
            digest = hashlib.sha256()
            with _open(f"/assets/files/{model_id}-model.glb", timeout=60) as response:
                while True:
                    chunk = response.read(65536)
                    if not chunk:
                        break
                    if stream.tell() + len(chunk) > info["bytes"]:
                        raise ValueError("GLB exceeds its declared size.")
                    digest.update(chunk)
                    stream.write(chunk)
            if stream.tell() != info["bytes"] or digest.hexdigest() != info["sha256"]:
                raise ValueError("GLB size or checksum mismatch.")
            _verify_glb(stream, info["bytes"])
            descriptor = AssetDescriptor(
                asset_id="horrd:" + model_id,
                variants=[AssetFileVariant(local_path=str(path), format=AssetFormat.GLB, preferred=True)],
                attribution=AssetAttribution(source_url=info["source_url"], license_spdx=info["license_spdx"],
                                             author="Horrd", title=info["title"]),
                preview=info["preview_url"], unit_hint=UnitHint.METER,
                extra={"sha256": info["sha256"], "bytes": info["bytes"]},
            )
            descriptor.validate()
            return descriptor.to_dict()
        except BaseException:
            stream.close()
            path.unlink(missing_ok=True)
            raise
