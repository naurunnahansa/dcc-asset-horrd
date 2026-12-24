# Horrd models for DCC-MCP

Find CC0 props by name, inspect a candidate and download a verified GLB for a DCC adapter. [Horrd](https://horrd.com/developers/) requires no API key. This extension only searches Horrd’s own models.

## Install

Tested with DCC-MCP CLI 0.23.4 and Core 0.22.5 and 0.22.6. Install this exact version using the pinned provider catalog.

```sh
dccmcp marketplace install dcc-asset-horrd --dcc blender --source https://raw.githubusercontent.com/naurunnahansa/dcc-asset-horrd/be3bace19d0caf727b19d7a773d78cb1572b859b/marketplace.json
```

Reload your adapter to discover the skill. For future updates, you can register the provider catalog and inspect the version it offers before installation.

```sh
dccmcp marketplace add naurunnahansa/dcc-asset-horrd
dccmcp marketplace inspect dcc-asset-horrd
dccmcp marketplace install dcc-asset-horrd --dcc blender --reload
```

The skill runs in Python. The host adapter is responsible for GLB support and scene import. No scene changes happen during a download.

## Try it

Ask your agent to find a hanging pothos on Horrd, show its preview and file size, then save the selected GLB in your existing project downloads directory.

| Tool | Input | Output |
| --- | --- | --- |
| `search_horrd_models` | `query`, optional `limit` from 1 to 50 | Model IDs, previews, license and original page |
| `get_horrd_model` | `model_id` | File size, SHA-256 and source details |
| `download_horrd_model` | `model_id`, existing `output_dir` | A local file and validated `asset_descriptor` with meter units, Y up and CC0 attribution metadata |

Search sends the query to horrd.com. Inspection and download send the model ID. The output path stays local. Downloads count against a [shared public IP quota](https://horrd.com/v1/quota). Each download creates a separate file, so reuse the returned descriptor when possible.

The downloader checks the source, size, SHA-256 and GLB header. It rejects redirects, files larger than 128 MiB and external image or buffer URIs. Verify that the chosen host supports GLB before importing. To undo the download, remove the returned file.

## Test

In a Python 3.12 environment with `dcc-mcp-core==0.22.5` installed, run `python -m unittest discover -s tests`. Tests use local fixtures and make no network calls.
