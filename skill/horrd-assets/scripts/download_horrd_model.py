from dcc_mcp_core.skill import skill_entry, skill_exception, skill_success

from _horrd import download


@skill_entry
def main(model_id: str, output_dir: str, **_):
    try:
        return skill_success("Download a Horrd model", asset_descriptor=download(model_id, output_dir))
    except Exception as exc:
        return skill_exception(exc, include_traceback=False, message="Download a Horrd model failed: " + str(exc))


if __name__ == "__main__":
    from dcc_mcp_core.skill import run_main

    run_main(main)
