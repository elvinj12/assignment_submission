import unittest

from tools import TOOLS, calculate


class CalculateToolTests(unittest.TestCase):
    def test_basic_operations(self):
        cases = [
            ("addition", [2, 3, 4], "9"),
            ("subtraction", [12, 3, 2], "7"),
            ("multiplication", [2, 3, 4], "24"),
            ("division", [120, 5, 2], "12"),
            ("average", [2, 4, 6], "4"),
            ("minimum", [2, 4, 6], "2"),
            ("maximum", [2, 4, 6], "6"),
        ]
        for operation, values, expected in cases:
            with self.subTest(operation=operation):
                self.assertEqual(
                    calculate.invoke({"operation": operation, "values": values}),
                    expected,
                )

    def test_division_by_zero_returns_clear_error(self):
        result = calculate.invoke(
            {"operation": "division", "values": [8, 2, 0]}
        )
        self.assertEqual(result, "Error: division by zero.")

    def test_subtraction_and_division_require_two_values(self):
        for operation in ("subtraction", "division"):
            with self.subTest(operation=operation):
                result = calculate.invoke(
                    {"operation": operation, "values": [8]}
                )
                self.assertIn("requires at least two", result)

    def test_empty_values_return_clear_error(self):
        result = calculate.invoke({"operation": "average", "values": []})
        self.assertEqual(result, "Error: provide at least one numeric value.")

    def test_existing_tools_remain_registered(self):
        self.assertEqual(
            {tool.name for tool in TOOLS},
            {
                "calculate",
                "web_search",
                "arxiv_search",
                "inspect_image_attachment",
                "read_excel_attachment",
                "read_python_attachment",
                "transcribe_mp3_attachment",
                "youtube_captions",
            },
        )


if __name__ == "__main__":
    unittest.main()
