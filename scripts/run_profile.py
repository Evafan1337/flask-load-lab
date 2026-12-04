#!/usr/bin/env python3
"""Run each CSV case in its own JMeter process on Linux or Windows."""
import argparse
import csv
import math
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent


def jmeter_command(explicit=None):
    name = 'jmeter.bat' if os.name == 'nt' else 'jmeter'
    candidate = explicit or os.environ.get('JMETER')
    if not candidate:
        local = ROOT / '.runtime' / 'apache-jmeter-5.6.3' / 'bin' / name
        candidate = str(local) if local.is_file() else shutil.which(name)
    if not candidate:
        raise ValueError('JMeter 5.6.3 not found. Set JMETER to its bin/jmeter or bin/jmeter.bat.')
    candidate = Path(shutil.which(candidate) or candidate).expanduser().resolve()
    jar = candidate if candidate.name.lower() == 'apachejmeter.jar' else candidate.parent / 'ApacheJMeter.jar'
    if not jar.is_file():
        raise ValueError(f'JMeter 5.6.3 jar not found: {jar}')
    java = Path(os.environ['JAVA_HOME']) / 'bin' / ('java.exe' if os.name == 'nt' else 'java') if os.environ.get('JAVA_HOME') else shutil.which('java')
    if not java or not Path(java).is_file():
        raise ValueError('Java not found. Set JAVA_HOME or add Java to PATH.')
    command = [str(java), '-Dfile.encoding=UTF-8', '-Xms64m', '-Xmx256m', '-XX:MaxMetaspaceSize=128m', '-jar', str(jar)]
    with tempfile.TemporaryDirectory(prefix='jmeter-version-') as temp:
        result = subprocess.run(command + ['--version'], cwd=temp, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
    if result.returncode or not re.search(rb'(?:^|\s)5\.6\.3(?:\s|$)', result.stdout):
        raise ValueError('JMeter 5.6.3 is required.')
    return command


def positive_number(value, name):
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f'{name} must be a positive number') from None
    if not math.isfinite(number) or number <= 0:
        raise ValueError(f'{name} must be a positive number')
    return number


def bounded_integer(value, name, maximum):
    value = str(value)
    if not re.fullmatch(r'[1-9][0-9]*', value) or int(value) > maximum:
        raise ValueError(f'{name} must be an integer from 1 to {maximum}')
    return int(value)


def read_profile(path, multiplier, duration_override):
    rows, seen = [], set()
    with Path(path).open(encoding='utf-8-sig', newline='') as source:
        reader = csv.DictReader(source)
        if reader.fieldnames != ['case', 'operations_per_hour', 'duration_seconds', 'jmx_path']:
            raise ValueError('Expected CSV header: case,operations_per_hour,duration_seconds,jmx_path')
        for number, row in enumerate(reader, 2):
            if None in row or any(v is None for v in row.values()):
                raise ValueError(f'Line {number}: expected four fields')
            name, intensity, duration, path = (row[k].strip() for k in reader.fieldnames)
            if not re.fullmatch(r'[A-Za-z0-9_-]+', name) or name in seen:
                raise ValueError(f'Line {number}: invalid or duplicate case')
            seen.add(name)
            rate = positive_number(intensity, f'Line {number}: operations_per_hour') * multiplier / 3600
            if not math.isfinite(rate * 60) or rate <= 0:
                raise ValueError(f'Line {number}: intensity is too high')
            duration = bounded_integer(duration, f'Line {number}: duration', 86400)
            plan = (ROOT / path).resolve()
            if not plan.is_file() or plan.suffix.lower() != '.jmx' or any(c in str(plan) for c in '\t\r\n'):
                raise ValueError(f'Line {number}: invalid JMX path: {path}')
            xml = ET.parse(plan)
            if plan == (ROOT / 'jmeter/case.jmx').resolve() and not any(e.get('testname') == name and e.tag == 'GenericController' for e in xml.iter()):
                raise ValueError(f'Line {number}: unknown case: {name}')
            rows.append((name, rate, duration_override or duration, plan))
    if not rows:
        raise ValueError('Profile has no cases')
    return rows


def successful_samples(path):
    try:
        with path.open(encoding='utf-8-sig', newline='') as source:
            reader = csv.DictReader(source)
            count = 0
            for row in reader:
                count += 1
                if row.get('success', '').lower() != 'true':
                    return False
            return count > 0
    except (OSError, UnicodeError, csv.Error):
        return False


def main():
    parser = argparse.ArgumentParser(description='Run JMeter GUI or parallel CSV profile')
    parser.add_argument('profile', nargs='?', default=str(ROOT / 'jmeter/load-profile.csv'))
    parser.add_argument('--gui', action='store_true', help='open the profiles JMX in JMeter GUI')
    parser.add_argument('--plan', default=str(ROOT / 'jmeter/profiles.jmx'), help='JMX to open with --gui')
    parser.add_argument('--jmeter', help='path to bin/jmeter, bin/jmeter.bat or ApacheJMeter.jar')
    parser.add_argument('--output-dir', default=os.environ.get('JMETER_OUTPUT_DIR', str(ROOT / 'reports')), help='directory for JTL and JMeter logs')
    parser.add_argument('--duration', default=os.environ.get('DURATION_SECONDS', ''))
    parser.add_argument('--multiplier', default=os.environ.get('LOAD_MULTIPLIER', '1'))
    parser.add_argument('--threads', default=os.environ.get('THREADS', '8'))
    parser.add_argument('--host', default=os.environ.get('HOST', '127.0.0.1'))
    parser.add_argument('--port', default=os.environ.get('PORT', '5000'))
    args = parser.parse_args()
    children, files = [], []
    run = None
    previous_term = None
    try:
        command = jmeter_command(args.jmeter)
        reports = Path(args.output_dir).expanduser().resolve()
        reports.mkdir(parents=True, exist_ok=True)
        if args.gui:
            plan = Path(args.plan).expanduser().resolve()
            if not plan.is_file() or plan.suffix.lower() != '.jmx':
                raise ValueError(f'JMX file not found: {plan}')
            descriptor, log_path = tempfile.mkstemp(prefix='jmeter-gui-', suffix='.log', dir=reports)
            os.close(descriptor)
            logs = Path(log_path)
            return subprocess.call(command + ['-t', str(plan), '-q', str(ROOT / 'jmeter/profiles.properties'), '-JPROFILE=smoke', '-Jjmeter.save.saveservice.default_encoding=UTF-8', '-j', str(logs)], cwd=ROOT)
        threads = bounded_integer(args.threads, 'THREADS', 1000)
        multiplier = positive_number(args.multiplier, 'LOAD_MULTIPLIER')
        duration = bounded_integer(args.duration, 'DURATION_SECONDS', 86400) if args.duration else None
        rows = read_profile(args.profile, multiplier, duration)
        run = Path(tempfile.mkdtemp(prefix='profile-' + time.strftime('%Y%m%dT%H%M%SZ-', time.gmtime()), dir=reports))
        (run / 'profile.tsv').write_text('case\toperations_per_hour\trps\ttarget_rpm\tduration_seconds\tjmx_path\n' + ''.join(f'{name}\t{rate*3600:.12g}\t{rate:.12g}\t{rate*60:.12g}\t{seconds}\t{plan}\n' for name, rate, seconds, plan in rows), encoding='utf-8')
        if os.environ.get('RUN_DIR_FILE'):
            Path(os.environ['RUN_DIR_FILE']).write_text(str(run) + '\n', encoding='utf-8')
        (run / '.running').touch()
        print(f'Results: {run}', flush=True)
        def terminate(_signum, _frame):
            raise KeyboardInterrupt
        previous_term = signal.signal(signal.SIGTERM, terminate)
        for name, rate, seconds, plan in rows:
            folder = run / name
            folder.mkdir()
            output = folder / 'results.jtl'
            arguments = ['-n', '-t', str(plan), '-q', str(ROOT / 'jmeter/profiles.properties'),
                         f'-JCASE={name}', f'-JINTENSITY={rate:.12g}', f'-JTARGET_RPM={rate*60:.12g}',
                         f'-JDURATION_SECONDS={seconds}', f'-JHOST={args.host}', f'-JPORT={args.port}',
                         f'-JTHREADS={threads}', f'-JRESULT_FILE={output}',
                         '-Jjmeter.save.saveservice.autoflush=true', '-Jjmeter.save.saveservice.default_encoding=UTF-8',
                         '-j', str(folder / 'jmeter.log')]
            if plan != (ROOT / 'jmeter/case.jmx').resolve():
                arguments.extend(['-l', str(output)])
            log = (folder / 'console.log').open('wb')
            files.append(log)
            children.append((name, output, subprocess.Popen(command + arguments, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)))
        failed = False
        for name, output, process in children:
            status = process.wait()
            if status or not successful_samples(output):
                print(f'{name}: JMeter failed or samples are missing/unsuccessful', file=sys.stderr)
                failed = True
        return 1 if failed else 0
    except (OSError, ValueError, ET.ParseError, csv.Error) as error:
        print(f'Error: {error}', file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print('Interrupted', file=sys.stderr)
        return 130
    finally:
        if previous_term is not None:
            signal.signal(signal.SIGTERM, previous_term)
        for _, _, process in children:
            if process.poll() is None:
                process.terminate()
        for _, _, process in children:
            if process.poll() is None:
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
        for log in files:
            log.close()
        if run is not None and (run / '.running').exists():
            (run / '.running').unlink()
            if 'failed' in locals() and not failed and len(children) == len(rows) and all(p.returncode == 0 for _, _, p in children):
                (run / '.success').touch()
            else:
                (run / '.failed').touch()


if __name__ == '__main__':
    sys.exit(main())
