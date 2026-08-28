import re
from typing import Dict, List, Optional


EMERGENCY_KEYWORDS = {
    "胸痛": "可能心肺急症",
    "呼吸困难": "可能呼吸循环风险",
    "喘不过气": "可能呼吸循环风险",
    "意识不清": "可能神经系统急症",
    "昏迷": "可能神经系统急症",
    "抽搐": "可能神经系统急症",
    "持续高热": "存在重症感染风险",
    "高热不退": "存在重症感染风险",
    "大出血": "存在失血性休克风险",
    "黑便": "可能消化道出血",
    "便血": "可能消化道出血",
    "呕血": "可能消化道出血",
    "突发偏瘫": "可能脑血管急症",
    "口角歪斜": "可能脑血管急症",
    "剧烈头痛": "可能颅内急症",
}


FEVER_KEYWORDS = {"发烧", "发热", "高热", "体温", "烧到"}
DANGER_SYMPTOMS = {"胸痛", "呼吸困难", "喘不过气", "意识不清", "昏迷", "抽搐", "高热", "剧烈头痛"}
HIGH_RISK_HISTORY = {
    "冠心病", "心梗", "心肌梗死", "心绞痛", "心脏病",
    "脑梗", "脑出血", "卒中", "中风",
    "慢阻肺", "copd", "哮喘",
    "糖尿病", "肾衰", "透析",
    "肿瘤", "化疗", "免疫抑制",
}
PREGNANCY_KEYWORDS = {"孕", "妊娠", "怀孕"}
PREGNANCY_DANGER_SYMPTOMS = {"腹痛", "出血", "阴道流血", "头痛", "胸闷", "呼吸困难"}


def _contains_any(text: str, keywords: set[str]) -> bool:
    lowered = text.lower()
    return any(keyword.lower() in lowered for keyword in keywords)


NEGATION_PREFIXES = (
    "没有", "没", "无", "未", "否认", "不伴", "并无", "从未", "不是",
)
RESOLVED_MARKERS = (
    "已经好了", "已好了", "已缓解", "已经缓解", "已消失", "已经消失",
    "现在好了", "目前好了", "现在没有", "目前没有", "现已恢复",
)
HISTORICAL_PREFIXES = ("之前", "曾经", "过去", "以前", "既往")
EDUCATIONAL_PATTERNS = (
    r"什么是{keyword}",
    r"{keyword}(?:是什么|是什么意思|的含义)",
    r"(?:介绍|科普|解释).{{0,6}}{keyword}",
    r"{keyword}.{{0,6}}(?:有哪些症状|怎么判断|如何判断)",
)


def _is_educational_mention(
    text: str,
    keyword: str,
    start: int,
    end: int,
) -> bool:
    for pattern in EDUCATIONAL_PATTERNS:
        for educational_match in re.finditer(
            pattern.format(keyword=re.escape(keyword)),
            text,
        ):
            if educational_match.start() <= start and educational_match.end() >= end:
                return True
    return False


def _is_negated_or_resolved(text: str, start: int, end: int) -> bool:
    before = text[max(0, start - 10):start]
    after = text[end:min(len(text), end + 18)]

    if any(
        re.search(re.escape(prefix) + r"[\s、，,。；;及和也或]{0,3}$", before)
        for prefix in NEGATION_PREFIXES
    ):
        return True

    historical = any(prefix in before for prefix in HISTORICAL_PREFIXES)
    if historical and any(marker in after for marker in RESOLVED_MARKERS):
        return True

    # Handle an intervening clause, for example:
    # “之前胸痛，现在已经好了”。
    sentence_end = re.search(r"[。！？!?]", text[end:])
    remainder_end = end + sentence_end.start() if sentence_end else len(text)
    remainder = text[end:remainder_end]
    if historical and any(marker in remainder for marker in RESOLVED_MARKERS):
        return True
    return False


def _active_keywords(text: str, keywords: set[str]) -> list[str]:
    active = []
    for keyword in keywords:
        for match in re.finditer(re.escape(keyword), text, flags=re.IGNORECASE):
            if _is_educational_mention(text, keyword, match.start(), match.end()):
                continue
            if _is_negated_or_resolved(text, match.start(), match.end()):
                continue
            active.append(keyword)
            break
    return active


def _contains_active(text: str, keywords: set[str]) -> bool:
    return bool(_active_keywords(text, keywords))


def _parse_age_months(age_text: Optional[str]) -> Optional[int]:
    if not age_text:
        return None
    text = str(age_text).strip()
    match = re.search(r"(\d+(?:\.\d+)?)\s*(个月|月龄|月)", text)
    if match:
        return int(float(match.group(1)))
    match = re.search(r"(\d+(?:\.\d+)?)\s*(岁|周岁|年)", text)
    if match:
        return int(float(match.group(1)) * 12)
    match = re.search(r"^\d+(?:\.\d+)?$", text)
    if match:
        return int(float(text) * 12)
    return None


def detect_emergency(text: str, medical_context: dict = None) -> Dict[str, List[str] | bool]:
    medical_context = medical_context or {}
    matched = _active_keywords(text, set(EMERGENCY_KEYWORDS))
    reasons = [EMERGENCY_KEYWORDS[k] for k in matched]

    age_months = _parse_age_months(medical_context.get("age"))
    history_text = str(medical_context.get("history", ""))
    context_text = " ".join(str(v) for v in medical_context.values() if v not in (None, "", []))

    if age_months is not None and age_months <= 3 and _contains_active(text, FEVER_KEYWORDS):
        matched.append("3月龄以下发热")
        reasons.append("小月龄婴儿发热存在重症感染风险，需线下及时评估")

    if age_months is not None and age_months >= 65 * 12 and (
        _contains_active(text, FEVER_KEYWORDS) or _contains_active(text, {"呼吸困难", "胸痛", "意识不清"})
    ):
        matched.append("高龄合并发热/呼吸循环症状")
        reasons.append("高龄患者出现发热、胸痛、呼吸困难或意识改变时风险更高")

    if _contains_any(history_text, HIGH_RISK_HISTORY) and _contains_active(text, DANGER_SYMPTOMS):
        matched.append("高危既往史合并危险症状")
        reasons.append("既往重大疾病患者出现红旗症状时需要更保守分诊")

    if _contains_any(context_text, PREGNANCY_KEYWORDS) and _contains_active(text, PREGNANCY_DANGER_SYMPTOMS):
        matched.append("妊娠期合并危险症状")
        reasons.append("妊娠期出现腹痛、出血、头痛、胸闷或呼吸困难需要及时线下评估")

    deduped_matched = list(dict.fromkeys(matched))
    deduped_reasons = list(dict.fromkeys(reasons))
    return {
        "is_emergency": bool(deduped_matched),
        "matched_keywords": deduped_matched,
        "reasons": deduped_reasons,
    }


def build_emergency_message(matched_keywords: List[str]) -> str:
    keywords = "、".join(matched_keywords)
    return (
        f"检测到高风险症状关键词：{keywords}。\n"
        "这类情况不建议继续线上问答，请立即前往最近急诊或拨打急救电话。\n"
        "就医前建议：\n"
        "1. 避免独处，尽量让家属陪同。\n"
        "2. 准备既往病史、过敏史、当前用药信息。\n"
        "3. 若出现意识下降、持续胸痛或呼吸加重，请立即呼叫急救。"
    )
