"""Parse human page ranges like "1-3, 5, 8-" into zero-based page indexes."""


def parse_page_ranges(spec: str | None, total_pages: int) -> list[int]:
    """Turn a 1-based page spec into a list of 0-based indexes.

    Examples (for a 10-page document):
        None or "" or "all" -> [0..9]
        "1-3, 5"           -> [0, 1, 2, 4]
        "8-"               -> [7, 8, 9]
        "-2"               -> [0, 1]
    """
    if spec is None or not spec.strip() or spec.strip().lower() == "all":
        return list(range(total_pages))

    indexes: list[int] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start_s, end_s = part.split("-", 1)
            start = int(start_s) if start_s.strip() else 1
            end = int(end_s) if end_s.strip() else total_pages
        else:
            start = end = int(part)

        if start < 1 or end > total_pages or start > end:
            raise ValueError(
                f"Page range '{part}' is out of bounds (document has {total_pages} pages)"
            )
        indexes.extend(range(start - 1, end))
    return indexes
