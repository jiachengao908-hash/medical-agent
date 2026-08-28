import unittest

from service.core.knowledge_intent import has_explicit_local_knowledge_intent


class LocalKnowledgeIntentTests(unittest.TestCase):
    def test_uploaded_document_request_matches(self):
        self.assertTrue(
            has_explicit_local_knowledge_intent(
                "请根据我上传的文档概括主要内容，并判断它是不是医疗资料。"
            )
        )

    def test_attachment_request_matches(self):
        self.assertTrue(has_explicit_local_knowledge_intent("请分析这份附件"))

    def test_knowledgebase_request_matches(self):
        self.assertTrue(has_explicit_local_knowledge_intent("结合个人知识库回答"))

    def test_plain_medical_question_does_not_match(self):
        self.assertFalse(
            has_explicit_local_knowledge_intent(
                "普通感冒伴低烧两天，需要关注哪些危险信号？"
            )
        )

    def test_follow_up_temperature_question_does_not_match(self):
        self.assertFalse(
            has_explicit_local_knowledge_intent("如果明天体温上升到39度呢？")
        )

    def test_word_information_is_not_treated_as_uploaded_material(self):
        self.assertFalse(
            has_explicit_local_knowledge_intent("还需要补充哪些健康资料？")
        )


if __name__ == "__main__":
    unittest.main()
