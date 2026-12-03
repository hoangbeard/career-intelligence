import unittest

from helpers import REPO_ROOT  # (importing helpers puts scripts/ on sys.path)
from lib.flat_yaml import FlatYamlError, parse_flat_yaml, parse_front_matter


class FlatYamlTest(unittest.TestCase):
    def test_parses_scalars_nulls_numbers_and_arrays(self):
        meta = parse_flat_yaml(
            "\n".join(
                [
                    'id: "JOB-2026-001"   # comment',
                    "match_score: 82",
                    "ratio: 1.50",
                    "recommendation: null",
                    "cv_used:",
                    'domains: ["appsec", "cloud"]',
                    "legacy: ['a', 'b']",
                    "plain: 'quoted'",
                    "  indented: ignored",
                ]
            )
        )
        self.assertEqual(
            meta,
            {
                "id": "JOB-2026-001",
                "match_score": 82,
                "ratio": 1.5,
                "recommendation": None,
                "cv_used": None,
                "domains": ["appsec", "cloud"],
                "legacy": ["a", "b"],
                "plain": "quoted",
            },
        )
        self.assertIsInstance(meta["match_score"], int)

    def test_keeps_hash_and_escaped_quotes_inside_double_quoted_strings(self):
        meta = parse_flat_yaml('notes: "C# role, \\"remote\\" # not a comment"')
        self.assertEqual(meta["notes"], 'C# role, "remote" # not a comment')

    def test_accepts_comments_after_values_and_hash_inside_list_items(self):
        meta = parse_flat_yaml(
            "\n".join(
                [
                    'empty: ""   # comment with "quotes"',
                    'list: []                          # e.g. ["2026-07-24 | Sam reached out"]',
                    'history: ["asked about ticket # 12"]',
                    "legacy: ['a # b']  # comment",
                ]
            )
        )
        self.assertEqual(
            meta, {"empty": "", "list": [], "history": ["asked about ticket # 12"], "legacy": ["a # b"]}
        )

    def test_rejects_values_it_would_have_to_cut_short(self):
        for line in (
            'notes: "said "later" today"',
            'notes: "said "#later" today"',
            'notes: "a" b',
            'notes: "see issue #4',
            'notes: "bad \\q escape"',
            'notes: ["said "later" today"]',
            'notes: ["a"] b',
            "notes: [",
        ):
            with self.subTest(line=line), self.assertRaisesRegex(FlatYamlError, '^line 1: "notes": '):
                parse_flat_yaml(line)

    def test_errors_name_the_file_and_line(self):
        text = '---\ncompany: "Acme"\nnotes: "a "b""\n---\n'
        with self.assertRaisesRegex(FlatYamlError, '^jobs/acme/company.md:3: "notes": text after the closing quote'):
            parse_front_matter(text, "jobs/acme/company.md")

    def test_reads_the_metadata_template(self):
        meta = parse_flat_yaml((REPO_ROOT / "templates" / "metadata.yml").read_text(encoding="utf-8"))
        self.assertEqual(meta["schema"], 5)
        self.assertEqual(meta["id"], "JOB-YYYY-NNN")
        self.assertEqual(meta["contact_history"], [])
        self.assertIsNone(meta["cv_used"])

    def test_reads_front_matter(self):
        self.assertEqual(parse_front_matter('---\ncompany: "Acme"\n---\n# Acme'), {"company": "Acme"})
        self.assertEqual(parse_front_matter("# no front matter"), {})


if __name__ == "__main__":
    unittest.main()
