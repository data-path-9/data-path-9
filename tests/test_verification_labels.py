import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import build


class VerificationLabelsTest(unittest.TestCase):
    def test_page_does_not_claim_all_records_were_checked_on_latest_date(self):
        html = (Path(__file__).resolve().parents[1] / 'docs' / 'index.html').read_text()
        self.assertNotRegex(html, r'every status verified [A-Z][a-z]+ \d{1,2}, \d{4}')
        self.assertNotIn('every status above was verified against the', html)
        self.assertIn('verification dates vary by record', html)


    def test_filter_counts_exclude_memorial_only_entries(self):
        import re
        filters = build.render_filters()
        visible = [r for r in build.CATALOG if r['category'] in build.rendered_shelf_cats()]
        all_match = re.search(r'data-filter="all"[^>]*>all <span class="count">(\d+)', filters)
        self.assertEqual(int(all_match.group(1)), len(visible))
        vanished = re.search(r'data-filter="vanished".*?<span class="count">(\d+)', filters)
        self.assertEqual(int(vanished.group(1)), sum(r['status'] == 'vanished' for r in visible))

    def test_mismatched_upstream_is_clearly_labeled(self):
        rec = {'name': 'awesome-hermes-agent', 'status': 'breathing',
               'repo': 'https://github.com/example/kling', 'upstream_mismatch': True,
               'held_fork': 'data-path-9/awesome-hermes-agent', 'human_one_liner': 'copy',
               'why_saved': 'upstream checked', 'category': 'fork-wing', 'verified': '2026-11-28'}
        ledger = build.render_copy_ledger([rec])
        self.assertNotIn('rel="noopener">awesome-hermes-agent</a>', ledger)
        self.assertIn('>parent repository</a>', ledger)

    def test_quiet_legend_matches_180_day_policy(self):
        legend = build.render_legend()
        self.assertIn('more than 180 days', legend)
        self.assertNotIn('no pushes ~12+ months', legend)

    def test_vanished_upstream_is_not_linked_in_story_or_copy_ledger(self):
        rec = {'name': 'old', 'status': 'vanished', 'repo': 'https://github.com/old/gone',
               'dead_url': 'https://github.com/old/gone', 'held_fork': 'data-path-9/old',
               'human_one_liner': 'old copy', 'why_saved': 'upstream unavailable',
               'category': 'fork-wing', 'verified': '2026-11-28'}
        story = build.render_entry(rec, 1)
        ledger = build.render_copy_ledger([rec])
        self.assertNotIn('href="https://github.com/old/gone"', story)
        self.assertNotIn('href="https://github.com/old/gone"', ledger)
        self.assertIn('href="https://github.com/data-path-9/old"', ledger)

    def test_page_does_not_promise_all_fields_checked(self):
        page = (Path(__file__).resolve().parents[1] / 'docs' / 'index.html').read_text()
        self.assertTrue('the day every field was checked' not in page)


if __name__ == '__main__':
    unittest.main()
