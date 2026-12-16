<p align="center">
  <img src="https://drdroid-public-content.s3.us-west-2.amazonaws.com/github-cover-image.png" alt="Doctor Droid Logo" width="30%" height="50%">

</p>



tl;dr Automate investigation of production issues with Doctor Droid Bot.

## Watch [Demo](https://www.youtube.com/watch?v=Uu3k-qQ3Pvw) of our v1.3.3 release
<p align="center">
  <a href="https://www.youtube.com/watch?v=Uu3k-qQ3Pvw">
    <img src="https://drdroid-public-content.s3.us-west-2.amazonaws.com/automate-investigations-thumbnail-github.png" alt="Doctor Droid Demo" width="60%" height="50%">
  </a>
</p>

<br>

## How does Doctor Droid automate investigations?

Doctor Droid is a bot that can automatically go to 15+ types of observability tools & servers, run commands and fetch data for you whenever you receive an alert.

This helps reduce the time taken to investigate an issue and can potentially completely automate it.


<p align="center">
  <img src="https://drdroid-public-content.s3.us-west-2.amazonaws.com/doctor-droid-automation.png" alt="How Doctor Droid works" width="75%" height="50%">
</p>

<br>

## How to configure Investigations in Doctor Droid?

You can **create PlayBooks** to configure investigations. **PlayBooks are intelligent documents that are connected to every part of your stack** where you might need to look for monitoring -- you can fetch logs, metrics, query databases, run commands on remote servers, fetch container data and even define custom API calls.

<p align="center">
  <img src="https://drdroid-public-content.s3.us-west-2.amazonaws.com/sample-investigation-playbook.png" alt="A Sample Playbook in Doctor Droid" width="75%" height="50%">
</p>


### Playground:
* The [sandbox](https://sandbox.drdroid.io/) has a few sample playbooks created.
* You can also check out the [#demo-alerts channel](https://join.slack.com/t/doctor-droid-demo/shared_invite/zt-2h6eap61w-Bmz76OEU6IykmDy673R1qQ) in community Slack workspace to see how automated replies are received for alerts.

## Getting Started

#### 1. [Documentation](https://docs.drdroid.io)

#### 2. Installation

Use this command to get started using Docker:
```
docker-compose -f deploy.docker-compose.yaml up -d
```
Looking for Helm chart or custom branch deployment? Read our installation doc [here](https://docs.drdroid.io/docs/installation).

### Secret handling

Connector values are encrypted in the database with Fernet. API tokens are stored as one-way SHA-256 digests and are returned in plaintext only once when created. For deployments, set a stable `PLAYBOOKS_ENCRYPTION_KEY` (a URL-safe base64 Fernet key) through your deployment secret store **before applying migrations**. Keep the key backed up and unchanged while encrypted values exist; changing or losing it makes those values unreadable. If unset, the application derives a development-compatible key from `DJANGO_SECRET_KEY`, which is not recommended for production. The connector-key migration encrypts existing plaintext rows and the API-token migration hashes existing tokens; the token migration cannot be reversed. Backups and historical logs created before those migrations may still contain secrets.

Connector settings can use `secret://NAME` or `env://NAME` references instead of literal secret values. By default, these resolve from environment variables at runtime. To integrate an external secret manager, set `PLAYBOOKS_SECRET_RESOLVER` to a dotted Python callable path; the callable receives the name after `secret://`. Connector metadata jobs pass IDs rather than credentials through Celery. Account owners and staff can manage secrets by default; grant `connectors.add_connectorkey` or `connectors.change_connectorkey` to Django users/groups for delegated access. Add custom fields to `PLAYBOOKS_SENSITIVE_FIELDS` (comma-separated) to redact them from execution data and logs.

#### 3. Learn more: Watch tutorials on our [YouTube](https://www.youtube.com/@DrDroidDev) channel

## Connect with us:
* Want to contribute? Read our [contribution guidelines](https://docs.drdroid.io/docs/contributing).

* For Feedback or Feature Requests: Share with us in Slack or Github issues.

* Bug Report? Create a [jam](https://jam.dev/) and share it with us on Github or Slack!

<center>

[Slack Community](https://join.slack.com/t/doctor-droid-demo/shared_invite/zt-2h6eap61w-Bmz76OEU6IykmDy673R1qQ)
| [Roadmap](/ROADMAP.md) | [Docs](https://docs.drdroid.io)
</center>
