import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GATELESS_DIR = ROOT / "core" / "gateless_v2"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(GATELESS_DIR) not in sys.path:
    sys.path.insert(0, str(GATELESS_DIR))

from core.matcher import KBMatcher
from core.normalizer import EnglishNormalizer, KoreanNormalizer
from core.gateless_v2.test_regression_v231 import run_regression


def test_v231_locked_regression_30_cases():
    summary = run_regression(verbose=False)
    assert summary["total"] == 30
    assert summary["failed"] == 0, f"Failures: {summary['failures']}"
    assert summary["passed"] == 30


def test_normalizers_and_kb_matcher_load():
    ko = KoreanNormalizer()
    en = EnglishNormalizer()
    assert ko.normalize("서울은 한국의 수도입니다.")
    assert en.normalize("The Earth revolves around the Sun.")

    matcher = KBMatcher(str(ROOT / "kb"))
    assert len(matcher.all_positives) > 0
