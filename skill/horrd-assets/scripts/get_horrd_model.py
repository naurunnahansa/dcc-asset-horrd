from dcc_mcp_core.skill import skill_entry, skill_exception, skill_success

from _horrd import inspect_model


@skill_entry
def main(model_id: str, **_):
    try:
        return skill_success("Inspect a Horrd model", model=inspect_model(model_id))
    except Exception as exc:
        return skill_exception(exc, include_traceback=False, message="Inspect a Horrd model failed: " + str(exc))


if __name__ == "__main__":
    from dcc_mcp_core.skill import run_main

    run_main(main)
