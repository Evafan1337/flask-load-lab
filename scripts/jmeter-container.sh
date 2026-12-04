#!/bin/sh
set -eu

JVM_ARGS="${JVM_ARGS:-} -Dfile.encoding=UTF-8"
export JVM_ARGS

plan=${1:-smoke}
case "$plan" in
    smoke|stability|maxperf|load) ;;
    *) echo 'Usage: docker compose run --rm jmeter smoke|stability|maxperf|load [-JNAME=value ...]' >&2; exit 2 ;;
esac
if [ "$#" -gt 0 ]; then shift; fi

bounded_integer() {
    value=$1
    maximum=$2
    case "$value" in
        ''|*[!0-9]*) return 1 ;;
    esac
    [ "$value" -ge 1 ] 2>/dev/null && [ "$value" -le "$maximum" ] 2>/dev/null
}

if [ "$plan" = load ]; then
    for argument in "$@"; do
        case "$argument" in
            -JPATH=/api/*|-JMETHOD=GET|-JMETHOD=POST|-JBODY=*) ;;
            -JUSERS=*)
                bounded_integer "${argument#*=}" 50 || { echo 'USERS: от 1 до 50.' >&2; exit 2; }
                ;;
            -JDURATION=*)
                bounded_integer "${argument#*=}" 300 || { echo 'DURATION: от 1 до 300 секунд.' >&2; exit 2; }
                ;;
            *)
                echo 'План load принимает PATH (внутри /api/), METHOD (GET или POST), BODY, USERS и DURATION через -J.' >&2
                exit 2
                ;;
        esac
    done
    set -- -t /plans/load.jmx -JHOST=flask -JPORT=5000 "$@"
else
    for argument in "$@"; do
        case "$argument" in
            -JPROFILE=*|-JPROFILE)
                echo 'Укажите профиль первым аргументом команды.' >&2
                exit 2
                ;;
            -J*=*) ;;
            *) echo 'Параметры профиля передаются в формате -JNAME=value.' >&2; exit 2 ;;
        esac
    done
    properties=${JMETER_PROPERTIES:-/plans/profiles.properties}
    if [ -z "${JMETER_PROPERTIES:-}" ]; then
        set -- -JHOST=flask "$@"
    fi
    set -- -t /plans/profiles.jmx -q "$properties" "-JPROFILE=$plan" "$@"
fi

stamp=$(date -u +%Y%m%dT%H%M%SZ)
output=$(mktemp -d "/reports/jmeter-${plan}-${stamp}-XXXXXX")
jmeter -n "$@" -Jjmeter.save.saveservice.default_encoding=UTF-8 \
    -l "$output/results.jtl" -j "$output/jmeter.log" \
    -e -o "$output/html"
test -s "$output/html/index.html" || { echo "Отчёт JMeter не создан. Журнал: $output/jmeter.log" >&2; exit 1; }
echo "HTML: reports/${output##*/}/html/index.html"

if [ "$plan" != load ]; then
    awk -F, -v profile="$plan" '
        NR == 1 {
            for (i = 1; i <= NF; i++) {
                if ($i == "success") success = i
                if ($i == "responseCode") code = i
                if ($i == "label") label = i
            }
            next
        }
        label && $label == "PROFILE CONFIG ERROR" { config_error = 1 }
        profile == "smoke" && seen[$label]++ { duplicate_label = 1 }
        success && code && $success == "true" && $code == "200" { ok++ }
        success && code && $success == "true" && $code == "201" { created++ }
        END {
            if (!label || NR < 2 || config_error) exit 1
            if (profile == "smoke" && (NR != 9 || ok != 7 || created != 1 || duplicate_label)) exit 1
        }
    ' "$output/results.jtl" || {
        echo "Профиль $plan: проверьте конфигурацию и результаты в $output/results.jtl и $output/jmeter.log." >&2
        exit 1
    }
fi
