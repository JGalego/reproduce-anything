"""Delta backups must not introduce Obsidian wikilinks into the archive."""
from datetime import datetime, timezone
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(os.environ.get('BEYIN_TEST_REPO', Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(ROOT / 'template/.claude/scripts'))
import beyin_v3_compact as compact

NOW = datetime(2026, 10, 26, 12, tzinfo=timezone.utc)


class DeltaWikilinkTest(unittest.TestCase):
    def test_delta_backup_of_text_without_links_creates_no_wikilink(self):
        with tempfile.TemporaryDirectory(prefix='compact-wikilink-') as tmp:
            root = Path(tmp).resolve()
            vault, state = root / 'vault', root / 'state'
            target = vault / '850-Companion'
            target.mkdir(parents=True)
            state.mkdir()
            live = target / 'Threads.md'
            text = ('# Threads\n\n## Active Threads\n### Thread: Konu\n'
                    + 'Sentetik açıklama. ' * 200 + '\n**Status:** eski\n'
                    + 'Sentetik başka açıklama. ' * 200 + '\n')
            changed = text.replace('eski', 'yeni')
            for version in (text, changed):
                live.write_bytes(version.encode('utf-8'))
                report = compact.compact(vault, state, now=NOW)
                self.assertEqual(report['files']['Threads.md']['backup'], 'written')

            archive = (target / 'Arşiv' / 'Threads-2026-10.md').read_text(encoding='utf-8')
            # Neither version has a link, so Obsidian must not find one in the archive.
            self.assertNotRegex(archive, r'\[\[[^\n]*\]\]')


if __name__ == '__main__':
    unittest.main()
