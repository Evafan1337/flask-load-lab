stage('Нагрузочный тест') {
    try {
        withEnv(["HOST=flask", "RUN_DIR_FILE=${env.WORKSPACE}/run_dir.txt", "JMETER_OUTPUT_DIR=/jmeter-results/jenkins/${env.JOB_NAME}/${env.BUILD_NUMBER}"]) {
            sh '''#!/usr/bin/env bash
set -euo pipefail
rm -f "$RUN_DIR_FILE"
mkdir -p "$JMETER_OUTPUT_DIR"
cd /workspace
./scripts/run-profile.sh 2>&1 | tee "$WORKSPACE/run.log" "$JMETER_OUTPUT_DIR/run.log"
'''
        }
    } finally {
        sh '''#!/usr/bin/env bash
set -eu
rm -rf "$WORKSPACE/results"
if [ -s "$WORKSPACE/run_dir.txt" ]; then
    run_dir=$(cat "$WORKSPACE/run_dir.txt")
    mkdir -p "$WORKSPACE/results"
    cp -a "$run_dir/." "$WORKSPACE/results/"
fi
'''
        archiveArtifacts artifacts: 'run.log,results/**', allowEmptyArchive: true
    }
}
