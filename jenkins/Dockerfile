FROM eclipse-temurin:17-jre-jammy AS jmeter

RUN (curl -fsSL --connect-timeout 15 https://archive.apache.org/dist/jmeter/binaries/apache-jmeter-5.6.3.tgz -o /tmp/jmeter.tgz \
    || curl -fsSL --connect-timeout 15 https://dlcdn.apache.org/jmeter/binaries/apache-jmeter-5.6.3.tgz -o /tmp/jmeter.tgz) \
    && echo '5978a1a35edb5a7d428e270564ff49d2b1b257a65e17a759d259a9283fc17093e522fe46f474a043864aea6910683486340706d745fcdf3db1505fd71e689083  /tmp/jmeter.tgz' | sha512sum -c - \
    && tar -xzf /tmp/jmeter.tgz -C /opt \
    && rm /tmp/jmeter.tgz


FROM jenkins/jenkins:lts-jdk21
USER root
RUN apt-get update && apt-get install -y --no-install-recommends python3 curl ca-certificates && rm -rf /var/lib/apt/lists/*
COPY --from=jmeter /opt/apache-jmeter-5.6.3 /opt/apache-jmeter-5.6.3
ENV JMETER=/opt/apache-jmeter-5.6.3/bin/jmeter
USER jenkins
RUN jenkins-plugin-cli --plugins workflow-aggregator
COPY --chown=jenkins:jenkins jenkins/init.groovy /usr/share/jenkins/ref/init.groovy.d/lab.groovy
ENV JAVA_OPTS="-Djenkins.install.runSetupWizard=false -Dfile.encoding=UTF-8"
