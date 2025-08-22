# Route53 DNS Change Notification Lambda

This repository contains the AWS Lambda function code that publishes a notification to an SNS topic whenever a DNS record in a monitored Route 53 hosted zone is updated. The Lambda is designed to be deployed via Terraform, together with EventBridge rules that detect Route 53 changes through CloudTrail events.

---

## Overview

* **Trigger:** EventBridge rule matching Route 53 `ChangeResourceRecordSets` API calls captured by CloudTrail.
* **Function:** A Python-based Lambda that formats the event details and publishes a message to an SNS topic.
* **Notification Channel:** Amazon SNS topic (subscribers can be email, HTTPS, SQS, etc.).

---

## Repository Structure

* `lambda_function.py` — Main Lambda handler. Reads the Route 53 change event, formats details, and publishes to SNS.
* Additional Terraform infrastructure code is managed in a separate repository or folder (see your infra project).

---

## Configuration

### SNS Topic ARN

The SNS topic ARN must be provided to the Lambda. There are two ways:

1. **Hardcoded in code** — Update the `TOPIC_ARN` variable at the top of `lambda_function.py`.
2. **Environment variable** — Set `SNS_TOPIC_ARN` as a Lambda environment variable. If present, it overrides the hardcoded value.

### Permissions

The Lambda execution role must have:

* `sns:Publish` permission scoped to the SNS topic ARN.
* Standard CloudWatch Logs permissions (`logs:CreateLogGroup`, `logs:CreateLogStream`, `logs:PutLogEvents`).

---

## Deployment

This repository only contains the Lambda code. Deployment is handled by Terraform:

1. Terraform looks up the existing hosted zone (e.g., `opsteam.click`).
2. Terraform provisions:

   * EventBridge rule that captures `ChangeResourceRecordSets` API calls for the zone.
   * IAM role and policy for the Lambda.
   * SNS topic and optional subscriptions.
   * Lambda function, packaging this Python code.
3. The Lambda is invoked whenever someone updates a DNS record.

---

## Usage

* Subscribe your email (or another endpoint) to the SNS topic created by Terraform.
* Make a DNS change in the monitored hosted zone (`opsteam.click`).
* Within seconds, you should receive a notification containing:

  * Hosted Zone ID
  * Change ID
  * Changed record details (name, type, TTL, values)
  * Initiating user
  * Timestamps

---

## Testing

To test locally:

```bash
pip install boto3
python -m unittest test_lambda_function.py
```

(You can add a test file simulating EventBridge events if desired.)

To test in AWS:

* Apply Terraform deployment.
* Change a record in the hosted zone.
* Verify a notification is published to the SNS topic.
