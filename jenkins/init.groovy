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
if (j.getItem('load-test') == null) {
    WorkflowJob job = j.createProject(WorkflowJob, 'load-test')
    job.setDefinition(new CpsFlowDefinition("node { load '/workspace/jenkins/pipeline.groovy' }", true))
    job.addProperty(new ParametersDefinitionProperty(
        new StringParameterDefinition('DURATION_SECONDS', '120', 'Длительность каждого кейса, секунды (1–86400).'),
        new StringParameterDefinition('LOAD_MULTIPLIER', '1', 'Множитель интенсивности из CSV, например 2.'),
        new StringParameterDefinition('THREADS', '8', 'Потоков JMeter на кейс.'),
    ))
    job.addProperty(new DisableConcurrentBuildsJobProperty())
    job.save()
}
