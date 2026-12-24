from dcc_mcp_core.skill import skill_entry, skill_exception, skill_success

from _horrd import search


@skill_entry
def main(query: str, limit: int = 10, **_):
    try:
        return skill_success("Search Horrd models", models=search(query, limit))
    except Exception as exc:
        return skill_exception(exc, include_traceback=False, message="Search Horrd models failed: " + str(exc))


if __name__ == "__main__":
    from dcc_mcp_core.skill import run_main

    run_main(main)
