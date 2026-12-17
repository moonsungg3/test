"""문제 3 ID 검사: 매핑(notes/FEATURE_MAP.md)과 문제 3 테스트 주석의 ID가 맞는지 본다. 검사 내용은 catalog/tests/ids.py에 있다."""

from django.test import SimpleTestCase

from catalog.tests import ids


class FeatureIdTests(SimpleTestCase):
    def test_ids_match_feature_map(self):
        errors = ids.check(3)
        self.assertFalse(errors, "ID가 어긋났다\n" + "\n".join(errors))
