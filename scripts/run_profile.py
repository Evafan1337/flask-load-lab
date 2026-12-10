#!/usr/bin/env python3
"""Run every UC plan at once, each in its own JMeter process."""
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

ROOT = Path(__file__).resolve().parent.parent
PROFILES = ('smoke', 'stability', 'maxperf')
UC_PLANS = (
    ('UC01', ROOT / 'jmeter' / 'ucs' / 'uc01_browse.jmx'),
    ('UC02', ROOT / 'jmeter' / 'ucs' / 'uc02_product.jmx'),
    ('UC03', ROOT / 'jmeter' / 'ucs' / 'uc03_checkout.jmx'),
    ('UC04', ROOT / 'jmeter' / 'ucs' / 'uc04_reviews.jmx'),
    ('UC05', ROOT / 'jmeter' / 'ucs' / 'uc05_inventory.jmx'),
)


def pacing_jar(jmeter_home):
    jar = ROOT / 'jmeter' / 'lib' / 'pacing-timer.jar'
    sources = sorted((ROOT / 'pacing' / 'src').rglob('*.java'))
    if not sources:
        raise ValueError('Pacing sources are missing')
    fresh = jar.is_file() and all(jar.stat().st_mtime >= source.stat().st_mtime for source in sources)
    home = Path(jmeter_home)
    libraries = sorted(home.joinpath('lib').glob('*.jar')) + sorted(home.joinpath('lib', 'ext').glob('*.jar'))
    if not any(path.name == 'ApacheJMeter_core.jar' for path in libraries):
        raise ValueError(f'JMeter core jar not found under {home}')
    if not fresh:
        javac = shutil.which('javac')
        archiver = shutil.which('jar')
        if not javac or not archiver:
            raise ValueError('javac and jar are required to build the pacing timer')
        classes = ROOT / 'pacing' / 'build' / 'classes'
        if classes.exists():
            shutil.rmtree(classes)
        classes.mkdir(parents=True)
        jar.parent.mkdir(parents=True, exist_ok=True)
        compile_env = os.environ.copy()
        compile_env['CLASSPATH'] = os.pathsep.join(str(path) for path in libraries)
        compiled = subprocess.run([javac, '--release', '17', '-encoding', 'UTF-8', '-d', str(classes), *map(str, sources)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False, env=compile_env)
        if compiled.returncode:
            raise ValueError(compiled.stdout.decode('utf-8', 'replace'))
        archived = subprocess.run([archiver, 'cf', str(jar), '-C', str(classes), '.'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
        if archived.returncode:
            raise ValueError(archived.stdout.decode('utf-8', 'replace'))
        core = next(path for path in libraries if path.name == 'ApacheJMeter_core.jar')
        checked = subprocess.run(['java', '-cp', f'{jar}{os.pathsep}{core}', 'lab.jmeter.PacingPlan'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
        if checked.returncode or b'pacing ok' not in checked.stdout:
            raise ValueError(checked.stdout.decode('utf-8', 'replace'))
    runtime_ext = Path(jmeter_home) / 'lib' / 'ext' / 'pacing-timer.jar'
    try:
        if not runtime_ext.is_file() or runtime_ext.stat().st_mtime < jar.stat().st_mtime:
            shutil.copyfile(jar, runtime_ext)
    except OSError:
        pass
    return jar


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


def bounded_integer(value, name, maximum, minimum=1):
    value = str(value)
    if not re.fullmatch(r'[0-9]+', value) or int(value) < minimum or int(value) > maximum:
        raise ValueError(f'{name} must be an integer from {minimum} to {maximum}')
    return int(value)


def validated_profile(value):
    if value not in PROFILES:
        raise ValueError(f'PROFILE must be one of: {", ".join(PROFILES)}')
    return value


def csv_rates():
    path = ROOT / 'jmeter' / 'load-profile.csv'
    with path.open(encoding='utf-8-sig', newline='') as source:
        return {row['case'].strip(): float(row['requests_per_hour']) for row in csv.DictReader(source)}


def flask_intensity(name, coefficient):
    rps = csv_rates()[name] / 3600.0 * float(coefficient or 1)
    return [
        ('THREADS', str(max(1, math.ceil(rps)))),
        ('TARGET_SPM', f'{0.9 * rps * 60:.4f}'),
        ('MAX_SPM', f'{rps * 60:.4f}'),
    ]


def uc_plans(only=None):
    catalog = list(UC_PLANS)
    if os.environ.get('SKIP_INVENTORY_UC', '').lower() in ('1', 'true', 'yes'):
        catalog = [item for item in catalog if item[0] != 'UC05']
    if only:
        plan = Path(only).expanduser().resolve()
        if not plan.is_file() or plan.suffix.lower() != '.jmx':
            raise ValueError(f'JMX file not found: {plan}')
        for name, path in UC_PLANS:
            if path.resolve() == plan:
                return ((name, path),)
        return ((plan.stem, plan),)
    missing = [str(path.relative_to(ROOT)) for _, path in catalog if not path.is_file()]
    if missing:
        raise ValueError('Missing UC plans: ' + ', '.join(missing))
    return tuple(catalog)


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


def optional_value(parser, *flags, env, kind):
    parser.add_argument(*flags, default=os.environ.get(env) or None, type=kind)


def main():
    parser = argparse.ArgumentParser(description='Run all UC plans in parallel, or open one in the GUI')
    parser.add_argument('profile', nargs='?', default=os.environ.get('PROFILE', 'smoke'))
    parser.add_argument('--gui', action='store_true', help='open one UC plan in the JMeter GUI')
    parser.add_argument('--plan', help='JMX for --gui, or the only UC to run')
    parser.add_argument('--jmeter', help='path to bin/jmeter, bin/jmeter.bat or ApacheJMeter.jar')
    parser.add_argument('--output-dir', default=os.environ.get('JMETER_OUTPUT_DIR', str(ROOT / 'reports')))
    parser.add_argument('--host', default=os.environ.get('HOST', '127.0.0.1'))
    parser.add_argument('--port', default=os.environ.get('PORT', '5000'))
    optional_value(parser, '--stability-ramp-up', env='STABILITY_RAMP_UP_SECONDS', kind=str)
    optional_value(parser, '--stability-duration', env='STABILITY_DURATION_SECONDS', kind=str)
    optional_value(parser, '--coefficient', env='COEFFICIENT', kind=str)
    optional_value(parser, '--stability-coefficient', env='STABILITY_COEFFICIENT', kind=str)
    optional_value(parser, '--maxperf-ramp-up', env='MAXPERF_RAMP_UP_SECONDS', kind=str)
    optional_value(parser, '--maxperf-step-seconds', env='MAXPERF_STEP_SECONDS', kind=str)
    optional_value(parser, '--maxperf-steps', env='MAXPERF_STEPS', kind=str)
    optional_value(parser, '--maxperf-max-profile', env='MAXPERF_MAX_PROFILE', kind=str)
    args = parser.parse_args()
    children, files = [], []
    run = None
    previous_term = None
    try:
        profile = validated_profile(args.profile)
        plans = uc_plans(args.plan if args.plan and not args.gui else None)
        command = jmeter_command(args.jmeter)
        jmeter_home = Path(command[command.index('-jar') + 1]).parents[1]
        needs_pacing = any(name == 'UC05' or 'uc05' in path.name.lower() for name, path in plans)
        if args.gui:
            gui_plan = Path(args.plan).name.lower() if args.plan else ''
            needs_pacing = 'uc05' in gui_plan
        pacing = pacing_jar(jmeter_home) if needs_pacing else None
        if args.stability_ramp_up is not None:
            bounded_integer(args.stability_ramp_up, 'STABILITY_RAMP_UP_SECONDS', 86400, 0)
        if args.stability_duration is not None:
            bounded_integer(args.stability_duration, 'STABILITY_DURATION_SECONDS', 86400)
        coefficient = args.coefficient if args.coefficient is not None else args.stability_coefficient
        if coefficient is not None:
            positive_number(coefficient, 'COEFFICIENT')
        if args.maxperf_ramp_up is not None:
            bounded_integer(args.maxperf_ramp_up, 'MAXPERF_RAMP_UP_SECONDS', 86400, 0)
        if args.maxperf_step_seconds is not None:
            bounded_integer(args.maxperf_step_seconds, 'MAXPERF_STEP_SECONDS', 86400)
        if args.maxperf_steps is not None:
            bounded_integer(args.maxperf_steps, 'MAXPERF_STEPS', 100)
        if args.maxperf_max_profile is not None:
            positive_number(args.maxperf_max_profile, 'MAXPERF_MAX_PROFILE')
        bounded_integer(args.port, 'PORT', 65535)
        properties = [
            ('PROFILE', profile),
            ('HOST', args.host),
            ('PORT', str(args.port)),
            ('STABILITY_RAMP_UP_SECONDS', args.stability_ramp_up),
            ('STABILITY_DURATION_SECONDS', args.stability_duration),
            ('COEFFICIENT', coefficient),
            ('MAXPERF_RAMP_UP_SECONDS', args.maxperf_ramp_up),
            ('MAXPERF_STEP_SECONDS', args.maxperf_step_seconds),
            ('MAXPERF_STEPS', args.maxperf_steps),
            ('LOAD_PROFILE', str((ROOT / 'jmeter' / 'load-profile.csv').resolve())),
        ]
        j_args = [f'-J{name}={value}' for name, value in properties if value is not None]
        inventory_host = os.environ.get('INVENTORY_HOST') or ('inventory' if args.host == 'flask' else '127.0.0.1')
        inventory_port = os.environ.get('INVENTORY_PORT', '8088')
        reports = Path(args.output_dir).expanduser().resolve()
        reports.mkdir(parents=True, exist_ok=True)
        def extra_args(name, plan):
            if name == 'UC05' or 'uc05' in plan.name.lower():
                extra = [f'-JHOST={inventory_host}', f'-JPORT={inventory_port}']
                if pacing is not None:
                    extra.append(f'-Juser.classpath={pacing.resolve()}')
                return extra
            if name in csv_rates():
                return [f'-J{key}={value}' for key, value in flask_intensity(name, coefficient)]
            return []
        if args.gui:
            plan = Path(args.plan).expanduser().resolve() if args.plan else UC_PLANS[0][1]
            if not plan.is_file() or plan.suffix.lower() != '.jmx':
                raise ValueError(f'JMX file not found: {plan}')
            gui_name = next((name for name, path in UC_PLANS if path.resolve() == plan), plan.stem)
            descriptor, log_path = tempfile.mkstemp(prefix='jmeter-gui-', suffix='.log', dir=reports)
            os.close(descriptor)
            return subprocess.call(command + ['-t', str(plan), '-q', str(ROOT / 'jmeter/profiles.properties'), *j_args, *extra_args(gui_name, plan), '-Jjmeter.save.saveservice.default_encoding=UTF-8', '-j', log_path], cwd=ROOT)
        run = Path(tempfile.mkdtemp(prefix='profile-' + time.strftime('%Y%m%dT%H%M%SZ-', time.gmtime()), dir=reports))
        (run / 'profile.tsv').write_text('case\tprofile\tjmx_path\n' + ''.join(f'{name}\t{profile}\t{plan}\n' for name, plan in plans), encoding='utf-8')
        if os.environ.get('RUN_DIR_FILE'):
            Path(os.environ['RUN_DIR_FILE']).write_text(str(run) + '\n', encoding='utf-8')
        (run / '.running').touch()
        print(f'Results: {run}', flush=True)
        def terminate(_signum, _frame):
            raise KeyboardInterrupt
        previous_term = signal.signal(signal.SIGTERM, terminate)
        for name, plan in plans:
            folder = run / name
            folder.mkdir()
            output = folder / 'results.jtl'
            arguments = ['-n', '-t', str(plan), '-q', str(ROOT / 'jmeter/profiles.properties'), *j_args, *extra_args(name, plan),
                         '-Jjmeter.save.saveservice.autoflush=true', '-Jjmeter.save.saveservice.default_encoding=UTF-8',
                         '-l', str(output), '-j', str(folder / 'jmeter.log')]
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
    except (OSError, ValueError, csv.Error) as error:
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
            if 'failed' in locals() and not failed and len(children) == len(plans) and all(p.returncode == 0 for _, _, p in children):
                (run / '.success').touch()
            else:
                (run / '.failed').touch()


if __name__ == '__main__':
    sys.exit(main())
