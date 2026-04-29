import unittest
from pathlib import Path

from test_ddddocr import CaptchaSolver


class MathCaptchaRegressionTest(unittest.TestCase):
    def test_four_arithmetic_captchas(self) -> None:
        solver = CaptchaSolver()
        cases = {
            "5": "5",
            "9": "9",
            "40": "40",
            "77": "77",
        }

        for stem, expected in cases.items():
            with self.subTest(image=stem):
                image_path = Path("test_cap") / f"{stem}.png"
                result, _, _, _ = solver.solve(str(image_path))
                self.assertEqual(result.lower(), expected.lower())


if __name__ == "__main__":
    unittest.main()
