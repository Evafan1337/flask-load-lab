import jenkins.model.Jenkins
import hudson.model.ParametersDefinitionProperty
import hudson.model.StringParameterDefinition
import hudson.security.FullControlOnceLoggedInAuthorizationStrategy
import hudson.security.HudsonPrivateSecurityRealm
import org.jenkinsci.plugins.workflow.cps.CpsFlowDefinition
import org.jenkinsci.plugins.workflow.job.WorkflowJob
import org.jenkinsci.plugins.workflow.job.properties.DisableConcurrentBuildsJobProperty
import java.nio.file.Files
import java.nio.file.attribute.PosixFilePermissions
import java.security.SecureRandom

Jenkins j = Jenkins.get()
File passwordFile = new File(j.rootDir, 'local-admin-password')
if (!j.isUseSecurity()) {
    byte[] bytes = new byte[24]
    new SecureRandom().nextBytes(bytes)
    String password = Base64.urlEncoder.withoutPadding().encodeToString(bytes)
    Files.writeString(passwordFile.toPath(), password)
    Files.setPosixFilePermissions(passwordFile.toPath(), PosixFilePermissions.fromString('rw-------'))
    def realm = new HudsonPrivateSecurityRealm(false)
    realm.createAccount('admin', password)
    j.setSecurityRealm(realm)
    def auth = new FullControlOnceLoggedInAuthorizationStrategy()
    auth.setAllowAnonymousRead(false)
    j.setAuthorizationStrategy(auth)
    j.save()
}
WorkflowJob job = j.getItem('load-test') as WorkflowJob
if (job == null) {
    job = j.createProject(WorkflowJob, 'load-test')
}
job.setDefinition(new CpsFlowDefinition("node { load '/workspace/jenkins/pipeline.groovy' }", true))
def existingParameters = job.getProperty(ParametersDefinitionProperty)
if (existingParameters != null) {
    job.removeProperty(existingParameters)
}
job.addProperty(new ParametersDefinitionProperty(
    new StringParameterDefinition('PROFILE', 'smoke', 'smoke, stability или maxperf. Запускаются все UC.'),
    new StringParameterDefinition('STABILITY_RAMP_UP_SECONDS', '30', 'Стабильность: долгий разгон, секунды.'),
    new StringParameterDefinition('STABILITY_DURATION_SECONDS', '120', 'Стабильность: длительность одной ступени после разгона, секунды.'),
    new StringParameterDefinition('COEFFICIENT', '1', 'Поправочный коэффициент к CSV (запросы/час). Целевой RPS = requests_per_hour / 3600 × коэффициент. Стабильность держит 90% этого максимума, последняя ступень максперфа — 100%.'),
    new StringParameterDefinition('MAXPERF_RAMP_UP_SECONDS', '5', 'Максперф: разгон внутри каждой ступени, секунды.'),
    new StringParameterDefinition('MAXPERF_STEP_SECONDS', '30', 'Максперф: длина ступени, включая разгон, секунды.'),
    new StringParameterDefinition('MAXPERF_STEPS', '4', 'Максперф: число ступеней.'),
))
if (job.getProperty(DisableConcurrentBuildsJobProperty) == null) {
    job.addProperty(new DisableConcurrentBuildsJobProperty())
}
job.save()
