"""Deterministic routing for explicit local-document requests."""

import re


_EXPLICIT_LOCAL_KNOWLEDGE_PATTERNS = (
    r"(?:我|刚刚?|之前)?上传(?:过|了|的)?(?:这|该|那)?(?:份|个)?(?:文档|文件|资料|附件)",
    r"(?:这|该|那)(?:份|个)?(?:文档|文件|资料|附件)",
    r"(?:文档|文件|附件)(?:里|中|内容|主要内容)",
    r"(?:根据|基于|结合)(?:我)?(?:上传的?)?(?:文档|文件|资料|附件|知识库)",
    r"(?:概括|总结|分析|解读|阅读|查看|判断).{0,8}(?:文档|文件|资料|附件)",
    r"(?:文档|文件|资料|附件).{0,8}(?:概括|总结|分析|解读|判断)",
    r"(?:个人|公共|本地)?知识库",
)


def has_explicit_local_knowledge_intent(message: str) -> bool:
    """Return True only when the user explicitly asks to use local documents."""
    normalized = re.sub(r"\s+", "", str(message or ""))
    if not normalized:
        return False
    return any(
        re.search(pattern, normalized, flags=re.IGNORECASE)
        for pattern in _EXPLICIT_LOCAL_KNOWLEDGE_PATTERNS
    )
