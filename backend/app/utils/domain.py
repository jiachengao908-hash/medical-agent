import os

# Domain-level configuration used by prompts and agent behavior.
APP_DOMAIN = os.getenv("APP_DOMAIN", "medical")
APP_NAME = os.getenv("APP_NAME", "医疗问诊智能助手")

MEDICAL_DISCLAIMER = (
    "以下内容仅供健康科普与就医参考，不能替代医生面诊与诊断。"
    "若出现胸痛、呼吸困难、意识改变、持续高热、抽搐或大出血等紧急情况，请立即线下急诊就医。"
)

