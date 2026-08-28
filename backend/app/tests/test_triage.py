import unittest

from service.core.triage import detect_emergency


class TriageAgeThresholdTests(unittest.TestCase):
    def test_adult_fever_is_not_misclassified_as_elderly_emergency(self):
        result = detect_emergency(
            "如果明天体温上升到39度呢？",
            {"age": "30", "temperature": "37.8℃"},
        )

        self.assertFalse(result["is_emergency"])
        self.assertNotIn("高龄合并发热/呼吸循环症状", result["matched_keywords"])

    def test_age_with_year_unit_is_not_misclassified(self):
        result = detect_emergency("现在发热了", {"age": "30岁"})

        self.assertFalse(result["is_emergency"])

    def test_65_year_old_with_fever_matches_elderly_rule(self):
        result = detect_emergency("现在发热了", {"age": "65"})

        self.assertTrue(result["is_emergency"])
        self.assertIn("高龄合并发热/呼吸循环症状", result["matched_keywords"])

    def test_65_year_old_with_year_unit_matches_elderly_rule(self):
        result = detect_emergency("现在发热了", {"age": "65岁"})

        self.assertTrue(result["is_emergency"])
        self.assertIn("高龄合并发热/呼吸循环症状", result["matched_keywords"])

    def test_three_month_old_with_fever_matches_infant_rule(self):
        result = detect_emergency("宝宝发热了", {"age": "3个月"})

        self.assertTrue(result["is_emergency"])
        self.assertIn("3月龄以下发热", result["matched_keywords"])

    def test_four_month_old_with_fever_does_not_match_infant_rule(self):
        result = detect_emergency("宝宝发热了", {"age": "4个月"})

        self.assertFalse(result["is_emergency"])

    def test_explicit_emergency_keyword_still_matches_for_adult(self):
        result = detect_emergency("我突然胸痛", {"age": "30"})

        self.assertTrue(result["is_emergency"])
        self.assertIn("胸痛", result["matched_keywords"])

    def test_negated_symptoms_are_not_emergency(self):
        result = detect_emergency("我没有胸痛，也没有呼吸困难", {"age": "30"})

        self.assertFalse(result["is_emergency"])

    def test_resolved_historical_symptom_is_not_emergency(self):
        result = detect_emergency("之前胸痛，现在已经好了", {"age": "30"})

        self.assertFalse(result["is_emergency"])

    def test_educational_question_is_not_emergency(self):
        result = detect_emergency("只是想问胸痛是什么意思", {"age": "30"})

        self.assertFalse(result["is_emergency"])

    def test_negated_fever_does_not_trigger_age_rule(self):
        result = detect_emergency("我没有发热", {"age": "70"})

        self.assertFalse(result["is_emergency"])

    def test_current_symptom_after_educational_question_still_matches(self):
        result = detect_emergency("胸痛是什么意思？我现在胸痛", {"age": "30"})

        self.assertTrue(result["is_emergency"])
        self.assertIn("胸痛", result["matched_keywords"])

    def test_active_symptom_is_not_hidden_by_another_negated_symptom(self):
        result = detect_emergency("没有胸痛，但现在呼吸困难", {"age": "30"})

        self.assertTrue(result["is_emergency"])
        self.assertNotIn("胸痛", result["matched_keywords"])
        self.assertIn("呼吸困难", result["matched_keywords"])


if __name__ == "__main__":
    unittest.main()
