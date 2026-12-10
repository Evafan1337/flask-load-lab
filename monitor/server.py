#!/usr/bin/env python3
"""Small read-only live view of the latest run-profile JTL files."""
import argparse
import csv
import json
import threading
import time
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / 'monitor' / 'index.html').read_bytes()


class Reader:
    def __init__(self, reports):
        self.reports = reports if isinstance(reports, (list, tuple)) else [reports]
        self.run = None
        self.files = {}
        self.lock = threading.Lock()

    def snapshot(self):
        with self.lock:
            runs = [p for root in self.reports for pattern in ('profile-*', 'jenkins/**/profile-*')
                    for p in root.glob(pattern) if p.is_dir() and (p / 'profile.tsv').exists()]
            runs.sort(key=lambda p: (p.name, str(p)))
            if not runs:
                return {'status': 'waiting', 'cases': [], 'series': []}
            run = runs[-1]
            if run != self.run:
                self.run, self.files = run, {}
            for path in run.glob('*/results.jtl'):
                data = self.files.setdefault(path, {'offset': 0, 'header': None, 'total': 0, 'errors': 0, 'elapsed': 0, 'seconds': defaultdict(int), 'labels': defaultdict(lambda: {'total': 0, 'errors': 0, 'elapsed': 0})})
                try:
                    with path.open('rb') as f:
                        if f.seek(0, 2) < data['offset']:
                            self.files.pop(path)
                            continue
                        f.seek(data['offset'])
                        raw = f.read()
                        split = raw.rfind(b'\n')
                        if split < 0:
                            continue
                        data['offset'] += split + 1
                    for line in raw[:split + 1].decode('utf-8').splitlines():
                        row = next(csv.reader([line]))
                        if data['header'] is None:
                            data['header'] = row
                            continue
                        item = dict(zip(data['header'], row))
                        try:
                            stamp = int(item['timeStamp']) // 1000
                            elapsed = int(item['elapsed'])
                            success = item['success'].lower() == 'true'
                        except (KeyError, ValueError):
                            continue
                        data['total'] += 1
                        data['errors'] += not success
                        data['elapsed'] += elapsed
                        data['seconds'][stamp] += 1
                        bucket = data['labels'][(item.get('label') or 'unknown', 'true' if success else 'false')]
                        bucket['total'] += 1
                        bucket['errors'] += not success
                        bucket['elapsed'] += elapsed
                except (OSError, UnicodeError, csv.Error):
                    continue
            cases, series = [], defaultdict(int)
            cutoff = int(time.time()) - 60
            for path, data in sorted(self.files.items()):
                data['seconds'] = defaultdict(int, {k: v for k, v in data['seconds'].items() if k >= cutoff})
                for stamp, count in data['seconds'].items():
                    series[stamp] += count
                cases.append({'name': path.parent.name, 'total': data['total'], 'errors': data['errors'],
                              'mean_ms': round(data['elapsed'] / data['total'], 1) if data['total'] else 0})
            status = 'running' if (run / '.running').exists() else 'failed' if (run / '.failed').exists() else 'finished' if (run / '.success').exists() else 'unknown'
            return {'run': run.name, 'status': status, 'cases': cases, 'series': sorted(series.items())}

    def prometheus(self):
        snap = self.snapshot()
        lines = [
            '# HELP jmeter_run_samples Completed JMeter samples in the latest run',
            '# TYPE jmeter_run_samples counter',
            '# HELP jmeter_run_errors Failed JMeter samples in the latest run',
            '# TYPE jmeter_run_errors counter',
            '# HELP jmeter_run_duration_milliseconds Sum of sample elapsed time in the latest run',
            '# TYPE jmeter_run_duration_milliseconds counter',
            '# HELP jmeter_run_samples_labeled Completed JMeter samples by label',
            '# TYPE jmeter_run_samples_labeled counter',
        ]
        if snap.get('status') == 'waiting':
            return '\n'.join(lines) + '\n'
        for case in snap['cases']:
            uc = prom_label(case['name'])
            lines.append(f'jmeter_run_samples{{uc="{uc}"}} {case["total"]}')
            lines.append(f'jmeter_run_errors{{uc="{uc}"}} {case["errors"]}')
            lines.append(f'jmeter_run_duration_milliseconds{{uc="{uc}"}} {case["mean_ms"] * case["total"] if case["total"] else 0}')
        with self.lock:
            for path, data in sorted(self.files.items()):
                uc = prom_label(path.parent.name)
                for (label, success), bucket in sorted(data.get('labels', {}).items()):
                    lines.append(
                        f'jmeter_run_samples_labeled{{uc="{uc}",label="{prom_label(label)}",success="{success}"}} {bucket["total"]}'
                    )
        return '\n'.join(lines) + '\n'


def prom_label(value):
    return str(value).replace('\\', '\\\\').replace('\n', ' ').replace('"', '\\"')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--reports', type=Path, action='append', help='results directory; may be specified multiple times')
    args = parser.parse_args()
    reader = Reader(args.reports or [ROOT / 'reports'])

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == '/':
                data, content_type = HTML, 'text/html; charset=utf-8'
            elif self.path == '/api/status':
                data, content_type = json.dumps(reader.snapshot(), ensure_ascii=False).encode(), 'application/json; charset=utf-8'
            elif self.path.split('?', 1)[0] == '/metrics':
                data, content_type = reader.prometheus().encode(), 'text/plain; version=0.0.4; charset=utf-8'
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header('Content-Type', content_type)
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f'Monitor: http://{args.host}:{args.port}/', flush=True)
    server.serve_forever()


if __name__ == '__main__':
    main()
