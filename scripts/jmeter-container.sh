#!/bin/sh
set -eu

JVM_ARGS="${JVM_ARGS:-} -Dfile.encoding=UTF-8"
export JVM_ARGS

plan=${1:-smoke}
case "$plan" in
    smoke|stability|maxperf|load|inventory) ;;
    *) echo 'Usage: docker compose run --rm jmeter smoke|stability|maxperf|load|inventory [-JNAME=value ...]' >&2; exit 2 ;;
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

stamp=$(date -u +%Y%m%dT%H%M%SZ)
output=$(mktemp -d "/reports/jmeter-${plan}-${stamp}-XXXXXX")

run_jmeter() {
    jmeter -n "$@" -Jjmeter.save.saveservice.default_encoding=UTF-8 \
        -Jjmeter.save.saveservice.autoflush=true
}

if [ "$plan" = inventory ]; then
    run_jmeter -t /plans/inventory.jmx -JHOST=inventory -JINVENTORY_PORT=8088 "$@" \
        -l "$output/results.jtl" -j "$output/jmeter.log" -e -o "$output/html"
elif [ "$plan" = load ]; then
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
    run_jmeter -t /plans/load.jmx -JHOST=flask -JPORT=5000 "$@" \
        -l "$output/results.jtl" -j "$output/jmeter.log" -e -o "$output/html"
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
    host_arg=
    if [ -z "${JMETER_PROPERTIES:-}" ]; then
        host_arg="-JHOST=flask"
    fi
    fail=0
    pids=
    coeff=1
    for argument in "$@"; do
        case "$argument" in
            -JCOEFFICIENT=*) coeff=${argument#*=} ;;
        esac
    done
    intensity_args() {
        awk -F, -v n="$1" -v coeff="$coeff" -v profile="$plan" '
            $1 == n {
                rps = $2 / 3600 * coeff
                threads = int(rps + 0.999)
                if (threads < 1) threads = 1
                printf "-JTHREADS=%d -JTARGET_SPM=%.4f -JMAX_SPM=%.4f", threads, rps * 0.9 * 60, rps * 60
            }
        ' /plans/load-profile.csv
    }
    for spec in UC01:/plans/ucs/uc01_browse.jmx UC02:/plans/ucs/uc02_product.jmx UC03:/plans/ucs/uc03_checkout.jmx UC04:/plans/ucs/uc04_reviews.jmx UC05:/plans/ucs/uc05_inventory.jmx; do
        name=${spec%%:*}
        file=${spec#*:}
        mkdir -p "$output/$name"
        extra=$host_arg
        if [ "$name" = UC05 ]; then
            extra="-JHOST=inventory -JPORT=8088"
        else
            extra="$host_arg $(intensity_args "$name")"
        fi
        run_jmeter -t "$file" -q "$properties" -JPROFILE="$plan" $extra "$@" \
            -l "$output/$name/results.jtl" -j "$output/$name/jmeter.log" &
        pids="$pids $!"
    done
    for pid in $pids; do
        wait "$pid" || fail=1
    done
    first=1
    for file in "$output"/UC*/results.jtl; do
        if [ ! -s "$file" ]; then
            echo "Пустой результат: $file" >&2
            fail=1
            continue
        fi
        if [ "$first" -eq 1 ]; then
            cat "$file" > "$output/results.jtl"
            first=0
        else
            tail -n +2 "$file" >> "$output/results.jtl"
        fi
    done
    if [ -s "$output/results.jtl" ]; then
        jmeter -g "$output/results.jtl" -o "$output/html" || fail=1
    else
        fail=1
    fi
    if [ "$fail" -ne 0 ]; then
        echo "Профиль $plan: проверьте $output" >&2
        exit 1
    fi
fi

test -s "$output/html/index.html" || { echo "Отчёт JMeter не создан. Журнал: $output/jmeter.log" >&2; exit 1; }
echo "HTML: reports/${output##*/}/html/index.html"

if [ "$plan" != load ] && [ "$plan" != inventory ]; then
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
            if (profile == "smoke" && (duplicate_label || ok + created < 10 || created < 2)) exit 1
        }
    ' "$output/results.jtl" || {
        echo "Профиль $plan: проверьте конфигурацию и результаты в $output/results.jtl и $output/jmeter.log." >&2
        exit 1
    }
fi
