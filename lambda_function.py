# lambda_function.py
import os
import json
import boto3
from datetime import datetime, timezone

# --- Replace this with the ARN created by your Terraform stack ---
TOPIC_ARN = "arn:aws:sns:us-east-1:123456789012:route53-dns-change-topic"
# Optionally allow override via env var if you prefer:
TOPIC_ARN = os.getenv("SNS_TOPIC_ARN", TOPIC_ARN)

sns = boto3.client("sns")


def _normalize_zone_id(zone_id: str | None) -> str | None:
    if not zone_id:
        return zone_id
    # Sometimes CloudTrail includes "/hostedzone/XYZ"
    return zone_id.split("/")[-1]


def _format_changes(changes: list | None) -> str:
    if not changes:
        return "No change details available (check CloudTrail event size/filters)."
    lines = []
    for ch in changes:
        action = ch.get("action")
        rr = ch.get("resourceRecordSet", {})
        name = rr.get("name")
        rtype = rr.get("type")
        ttl = rr.get("TTL")
        # Values may exist under resourceRecords or aliasTarget
        values = []
        for rrval in rr.get("resourceRecords", []) or []:
            v = rrval.get("value")
            if v:
                values.append(v)
        alias = rr.get("aliasTarget", {})
        if alias:
            values.append(f"ALIAS -> {alias.get('DNSName')} (HZ {alias.get('hostedZoneId')})")
        values_str = ", ".join(values) if values else "(no values shown)"
        lines.append(f"- {action}: {name} {rtype} TTL={ttl} => {values_str}")
    return "\n".join(lines)


def handler(event, context):
    """
    Expects events of type: source=aws.route53, detail-type=AWS API Call via CloudTrail,
    eventName=ChangeResourceRecordSets
    """
    try:
        detail = event.get("detail", {})
        event_name = detail.get("eventName")
        event_time = detail.get("eventTime")
        user = (detail.get("userIdentity", {}) or {}).get("arn") or detail.get("userAgent") or "unknown"
        zone_id_raw = (((detail.get("requestParameters", {}) or {}).get("hostedZoneId")) or None)
        zone_id = _normalize_zone_id(zone_id_raw)
        changes = (((detail.get("requestParameters", {}) or {}).get("changeBatch", {}) or {}).get("changes"))

        change_id = (((detail.get("responseElements", {}) or {}).get("changeInfo", {}) or {}).get("id"))
        # eventTime comes as ISO string; keep as-is and add received time
        received_at = datetime.now(timezone.utc).isoformat()

        subject = f"Route53 DNS change detected (hosted zone {zone_id or 'unknown'})"
        message_lines = [
            "Route 53 DNS change detected.",
            f"- Event: {event_name}",
            f"- HostedZoneId: {zone_id or 'unknown'}",
            f"- ChangeId: {change_id or 'n/a'}",
            f"- InitiatedBy: {user}",
            f"- EventTime (CloudTrail): {event_time}",
            f"- ReceivedAt (Lambda): {received_at}",
            "",
            "Changes:",
            _format_changes(changes),
            "",
            "Raw event (truncated to 4 KB):",
            json.dumps(event, separators=(',', ':'), default=str)[:4096]
        ]
        message = "\n".join(message_lines)

        resp = sns.publish(
            TopicArn=TOPIC_ARN,
            Subject=subject[:100],  # SNS subject limit
            Message=message
        )

        return {
            "status": "ok",
            "sns_message_id": resp.get("MessageId"),
            "topic_arn": TOPIC_ARN,
            "hosted_zone_id": zone_id,
            "change_id": change_id
        }

    except Exception as e:
        # Send failure notification as well (optional but helpful)
        err_msg = f"Route53 change notification Lambda failed: {e}"
        try:
            sns.publish(
                TopicArn=TOPIC_ARN,
                Subject="Route53 DNS change notification FAILED",
                Message=err_msg + "\n\nEvent snippet:\n" + json.dumps(event)[:2048]
            )
        except Exception:
            pass
        raise
