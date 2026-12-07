def join_list(joining_list: list | None, join_txt: str = "\n") -> str:
    r"""
    Utility to join a list.

    Functionally equivalent to:
    "" if joining_list is None else "\n".join(joining_list)
    """
    if not joining_list:
        return ""

    return join_txt.join(joining_list)
