"""Bounded extraction and readable publication; no live Profile writes."""
import tempfile
import unittest
import os
import subprocess
import sys
import shutil
from pathlib import Path
from unittest.mock import patch

import graphify_ops as ops


class SyncSafetyTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('graphify'), 'native Graphify is required')
    def test_fresh_native_output_preserves_edit_add_delete_import_resolution(self):
        with tempfile.TemporaryDirectory(prefix='ast-', dir=ops.io_path(tempfile.gettempdir())) as tmp:
            # macOS temp dirs live under the /var -> /private/var symlink, which reject_links refuses.
            root = Path(tmp[4:]) if os.name == 'nt' else Path(tmp).resolve()
            (root / 'source').mkdir()
            caller = root / 'source/caller.py'
            caller.write_text('from callee import target\nfrom added import fresh\n'
                              'def caller(): return target() + fresh()\n')
            callee = root / 'source/callee.py'
            callee.write_text('def target(): return 1\n')
            (root / 'source/window.pyw').write_text('def window(): return 2\n')
            relative = '/'.join(['nested_' + 'x' * 35] * 6 + ['long.py'])
            long_path = ops.io_path(root / 'source' / relative)
            long_path.parent.mkdir(parents=True)
            long_path.write_text('def long_example(): return 3\n')
            cfg = {'vault': str(root / 'vault'), 'runtime': str(root / 'runtime'),
                   'extensions': ['.py', '.pyw'], 'graphify': shutil.which('graphify')}
            project = {'id': 'p', 'name': 'fixture', 'path': str(root)}
            command = ops.command
            observed = []

            def fresh_extract(argv, **kwargs):
                if argv[1] == 'extract':
                    output = Path(argv[argv.index('--out') + 1]) / 'graphify-out'
                    self.assertFalse(output.exists(), 'Unaccepted native state was reused')
                    observed.append(True)
                return command(argv, **kwargs)

            with patch.object(ops, 'command', side_effect=fresh_extract):
                for phase in ('initial', 'edit-callee', 'add-file', 'delete-callee'):
                    if phase == 'edit-callee':
                        callee.write_text('def renamed(): return 5\n')
                    elif phase == 'add-file':
                        (root / 'source/added.py').write_text('def fresh(): return 7\n')
                    elif phase == 'delete-callee':
                        callee.unlink()
                    meta, _ = ops.rebuild(cfg, project, {}, 'fixture')
                    graph = ops.load(ops.graph_path(cfg, project), {})
                    self.assertTrue(any(n.get('source_file') == 'window.pyw' and n.get('label') == 'window()'
                                        for n in graph['nodes']))
                    self.assertTrue(any(n.get('source_file') == relative and n.get('label') == 'long_example()'
                                        for n in graph['nodes']))
                    if phase in ('add-file', 'delete-callee'):
                        labels = {n['id']: n.get('label') for n in graph['nodes']}
                        self.assertTrue(any(labels.get(e['source']) == 'caller()' and labels.get(e['target']) == 'fresh()'
                                            and e.get('relation') == 'calls' for e in graph['edges']))
                    if phase != 'initial':
                        self.assertFalse(any(n.get('label') == 'target()' for n in graph['nodes']))
                    if phase == 'delete-callee':
                        self.assertFalse(any(n.get('source_file') == 'callee.py' for n in graph['nodes']))
                        self.assertTrue(any(e.get('relation') == 'imports_from' and e['target'] == 'callee'
                                            for e in graph['edges']))
                self.assertEqual(len(observed), 4)

    @unittest.skipUnless(os.name == 'nt', 'Windows process-tree timeout cleanup')
    def test_timeout_stops_owned_child_process(self):
        import csv
        work = Path(__file__).parent / 'test-work'
        work.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            root = Path(tmp)
            pid_file = root / 'child.pid'
            script = root / 'spawn.py'
            script.write_text(
                'import subprocess,sys,time\nfrom pathlib import Path\n'
                'child=subprocess.Popen([sys.executable,"-c","import time; time.sleep(60)"],'
                'stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)\n'
                'Path(sys.argv[1]).write_text(str(child.pid))\ntime.sleep(60)\n')
            child_pid = None
            try:
                with self.assertRaises(subprocess.TimeoutExpired):
                    ops.command([sys.executable, script, pid_file], timeout=2)
                child_pid = int(pid_file.read_text())
                listing = subprocess.check_output(
                    ['tasklist', '/FI', 'PID eq ' + str(child_pid), '/FO', 'CSV', '/NH'], text=True)
                self.assertFalse(any(len(row) > 1 and row[1] == str(child_pid)
                                     for row in csv.reader(listing.splitlines())),
                                 'Timed-out command left its owned child running')
            finally:
                if child_pid is None and pid_file.exists():
                    child_pid = int(pid_file.read_text())
                if child_pid is not None:
                    subprocess.run(['taskkill', '/PID', str(child_pid), '/T', '/F'], capture_output=True)

    def test_invalid_exclusion_values_cannot_replace_existing_outputs(self):
        work = Path(__file__).parent / 'test-work'
        work.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            root = Path(tmp)
            (root / 'source/nested').mkdir(parents=True)
            (root / 'source/nested/a.py').write_text('def example(): return 1\n')
            cfg = {'vault': str(root / 'vault'), 'runtime': str(root / 'runtime'),
                   'extensions': ['.py'], 'graphify': 'fixture'}
            project = {'id': 'p', 'name': 'fixture', 'path': str(root)}

            def extract(argv, **kwargs):
                if argv[1] == 'extract':
                    output = Path(argv[argv.index('--out') + 1]) / 'graphify-out/graph.json'
                    ops.publish(output, ops.packed({'nodes': [{'id': 'a', 'label': 'example()'}], 'edges': []}))
                return ''

            with patch.object(ops, 'command', side_effect=extract):
                meta, _ = ops.rebuild(cfg, project, {}, 'fixture')
            paths = [ops.graph_path(cfg, project), Path(meta['cache']) / 'graphify-out/graph.json',
                     Path(meta['cache']) / 'manifest.json']
            before = [p.read_bytes() for p in paths]
            for invalid in ('generated/*', {'*': 'generated'}, None, 42, [1], ['generated/*', None]):
                invalid_cfg = {**cfg, 'source_exclusions': {'p': invalid}}
                with self.subTest(invalid=invalid), patch.object(ops, 'command', return_value='') as command:
                    with self.assertRaisesRegex(ValueError, 'INVALID_SOURCE_EXCLUSIONS'):
                        ops.rebuild(invalid_cfg, project, meta, 'fixture')
                    command.assert_not_called()
                    self.assertEqual([p.read_bytes() for p in paths], before)
            self.assertEqual(set(ops.source_files(root, {'.py'}, [])), {'nested/a.py'})
            self.assertEqual(set(ops.source_files(root, {'.py'}, ())), {'nested/a.py'})
            self.assertEqual(ops.failure_details(ValueError('INVALID_SOURCE_EXCLUSIONS')),
                             {'error_type': 'ValueError', 'error_code': 'INVALID_SOURCE_EXCLUSIONS'})

    def test_failure_details_distinguish_timeout_size_and_source_change_without_raw_output(self):
        work = Path(__file__).parent / 'test-work'
        work.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            root = Path(tmp)
            project = {'id': 'p', 'name': 'fixture', 'path': str(root), 'origin': 'fixture'}
            cfg = {'vault': str(root / 'vault'), 'runtime': str(root / 'runtime')}
            cases = [
                (ops.subprocess.TimeoutExpired(['secret-argument'], 600, output='sensitive output'),
                 {'error_type': 'TimeoutExpired', 'error_code': 'EXTRACTION_TIMEOUT', 'timeout_seconds': 600}),
                (ops.GraphTooLargeError(600_000_000),
                 {'error_type': 'GraphTooLargeError', 'error_code': 'GRAPH_TOO_LARGE',
                  'size_bytes': 600_000_000, 'limit_bytes': ops.MAX_GRAPH_BYTES}),
                (RuntimeError('Source changed during extraction; previous graph retained'),
                 {'error_type': 'RuntimeError', 'error_code': 'SOURCE_CHANGED_DURING_EXTRACTION'}),
            ]
            for error, expected in cases:
                with self.subTest(error=type(error).__name__), \
                     patch.object(ops, 'discover', return_value=[project]), \
                     patch.object(ops, 'command', return_value='fixture'), \
                     patch.object(ops, 'rebuild', side_effect=error):
                    result = ops.run(cfg)
                self.assertEqual(result.get('error_details', {}).get('p'), expected)
                self.assertNotIn('sensitive', ops.packed(result))
                self.assertNotIn('secret-argument', ops.packed(result))
            with patch.object(ops, 'discover', return_value=[]), \
                 patch.object(ops, 'global_graph', side_effect=ops.GraphTooLargeError(600_000_000)):
                result = ops.run(cfg, discovery_only=True)
            self.assertEqual(result.get('error_details', {}).get('Global graph'), cases[1][1])

    def test_timeout_or_oversized_project_retains_vault_cache_and_manifest(self):
        work = Path(__file__).parent / 'test-work'
        work.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            root = Path(tmp)
            (root / 'source').mkdir()
            code = root / 'source/a.py'
            code.write_text('def example(): return 1\n')
            cfg = {'vault': str(root / 'vault'), 'runtime': str(root / 'runtime'),
                   'extensions': ['.py'], 'graphify': 'fixture'}
            project = {'id': 'p', 'name': 'fixture', 'path': str(root)}
            label = 'example()'

            def extract(argv, **kwargs):
                if argv[1] == 'extract':
                    output = Path(argv[argv.index('--out') + 1]) / 'graphify-out/graph.json'
                    ops.publish(output, ops.packed({'nodes': [{'id': 'a', 'label': label}], 'edges': []}))
                return ''

            with patch.object(ops, 'command', side_effect=extract):
                meta, _ = ops.rebuild(cfg, project, {}, 'fixture')
                paths = [ops.graph_path(cfg, project), Path(meta['cache']) / 'graphify-out/graph.json',
                         Path(meta['cache']) / 'manifest.json']
                before = [p.read_bytes() for p in paths]
                code.write_text('def example(): return 2\n')
                label = '한' * 3000
                with patch.object(ops, 'MAX_GRAPH_BYTES', 4096, create=True):
                    with self.assertRaisesRegex(ValueError, 'GRAPH_TOO_LARGE'):
                        ops.rebuild(cfg, project, meta, 'fixture')
                self.assertEqual([p.read_bytes() for p in paths], before)
                with patch.object(ops, 'command', side_effect=ops.subprocess.TimeoutExpired(['fixture'], 300)):
                    with self.assertRaises(ops.subprocess.TimeoutExpired):
                        ops.rebuild(cfg, project, meta, 'fixture')
                self.assertEqual([p.read_bytes() for p in paths], before)
                def changed_during_extraction(argv, **kwargs):
                    result = extract(argv, **kwargs)
                    if argv[1] == 'extract':
                        code.write_text('def example(): return 3\n')
                    return result

                with patch.object(ops, 'command', side_effect=changed_during_extraction):
                    with self.assertRaisesRegex(RuntimeError, 'Source changed during extraction'):
                        ops.rebuild(cfg, project, meta, 'fixture')
                self.assertEqual([p.read_bytes() for p in paths], before)

    def test_oversized_union_retains_global_graph_manifest_and_report(self):
        work = Path(__file__).parent / 'test-work'
        work.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            root = Path(tmp)
            cfg = {'vault': str(root / 'vault')}
            state = {'projects': {}}
            ops.global_graph(cfg, [], state)
            paths = [root / 'vault/Global/graphify-out/graph.json',
                     root / 'vault/Global/manifest.json', root / 'vault/Global/graphify-out/GRAPH_REPORT.md']
            before = [p.read_bytes() for p in paths]
            projects = [{'id': 'p' + str(i), 'name': 'fixture', 'path': str(root / str(i))}
                        for i in range(2)]
            graph = {'nodes': [{'id': 'a', 'label': '한' * 350}], 'edges': []}
            for project in projects:
                data = ops.packed(graph)
                self.assertLess(len(data.encode('utf-8')), 3000)
                ops.publish(ops.graph_path(cfg, project), data)
            self.assertGreater(len(ops.packed(ops.merge_graphs(projects, {p['id']: graph for p in projects})).encode('utf-8')), 3000)
            with patch.object(ops, 'MAX_GRAPH_BYTES', 3000, create=True):
                with self.assertRaisesRegex(ValueError, 'GRAPH_TOO_LARGE'):
                    ops.global_graph(cfg, projects, state)
            self.assertEqual([p.read_bytes() for p in paths], before)

    def test_extraction_timeout_is_project_scoped_validated_and_recorded(self):
        work = Path(__file__).parent / 'test-work'
        work.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            root = Path(tmp)
            (root / 'source').mkdir()
            (root / 'source/a.py').write_text('def example(): return 1\n')
            cfg = {'vault': str(root / 'vault'), 'runtime': str(root / 'runtime'),
                   'extensions': ['.py'], 'graphify': 'fixture',
                   'extract_timeout_seconds': 310,
                   'project_extract_timeout_seconds': {'selected': 600}}
            project = {'id': 'selected', 'name': 'fixture', 'path': str(root)}
            timeouts = []

            def extract(argv, timeout=180, **kwargs):
                if argv[1] == 'extract':
                    timeouts.append(timeout)
                    output = Path(argv[argv.index('--out') + 1]) / 'graphify-out/graph.json'
                    ops.publish(output, ops.packed({'nodes': [], 'edges': []}))
                return ''

            with patch.object(ops, 'command', side_effect=extract), \
                 patch.object(ops.time, 'perf_counter', side_effect=[10, 12.5, 20, 23, 30, 34]):
                meta, changed = ops.rebuild(cfg, project, {}, 'fixture')
                other, _ = ops.rebuild(cfg, {**project, 'id': 'other'}, {}, 'fixture')
                default, _ = ops.rebuild({k: v for k, v in cfg.items()
                                         if k not in {'extract_timeout_seconds', 'project_extract_timeout_seconds'}},
                                        {**project, 'id': 'default'}, {}, 'fixture')
            self.assertTrue(changed)
            self.assertEqual(timeouts, [600, 310, 300])
            self.assertEqual(meta['extract_timeout_seconds'], 600)
            self.assertEqual(other['extract_timeout_seconds'], 310)
            self.assertEqual(default['extract_timeout_seconds'], 300)
            self.assertEqual([meta['extract_seconds'], other['extract_seconds'], default['extract_seconds']],
                             [2.5, 3, 4])
            self.assertEqual(meta['graph_bytes'], ops.graph_path(cfg, project).stat().st_size)
            for invalid in (0, -1, True, '600', None, 1.5):
                invalid_cfg = {**cfg, 'project_extract_timeout_seconds': {'selected': invalid}}
                with self.subTest(invalid=invalid), patch.object(ops, 'command') as command:
                    with self.assertRaisesRegex(ValueError, 'INVALID_EXTRACT_TIMEOUT_SECONDS'):
                        ops.rebuild(invalid_cfg, project, {}, 'fixture')
                    command.assert_not_called()


if __name__ == '__main__':
    unittest.main()
