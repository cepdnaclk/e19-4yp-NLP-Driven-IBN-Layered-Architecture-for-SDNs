The user intent is to configure network policies that ensure Voice over IP (VoIP) calls receive guaranteed bandwidth of at least 100 Mbps and maintain a packet loss rate below 0.029% for high-quality communication. This requires setting Quality of Service (QoS) parameters to prioritize VoIP traffic, as it is sensitive to bandwidth and packet loss. The configuration focuses on the QoS section, specifying the application as VoIP with high priority and the required bandwidth. Since packet loss rate is not a direct field in the schema, it is implied through QoS settings and monitoring via logs. Access Control Lists (ACL) are not specified in the intent, so no rules are added. Logging filters are included to monitor VoIP application performance over a 24-hour window, aiding in compliance with the intent.

JSON Configuration:
\json
{
    "intent": "Ensure that Voice over IP (VoIP) calls are guaranteed a minimum bandwidth of 100 Mbps and maintain a packet loss rate under 0.029%.",
    "config": {
        "intent_id": "INT-20241020120000",
        "user_role": "admin",
        "timestamp": "2024-10-20T12:00:00.000Z",
        "QOS": {
            "application": "VOIP",
            "protocol": "voip",
            "bandwidth": "100Mbps",
            "priority": "high"
        },
        "ACL": {
            "rules": []
        },
        "LOGS": {
            "filters": [
                {
                    "hosts": null,
                    "ports": null,
                    "application": "VOIP",
                    "time_window": "24h"
                }
            ]
        }
    }
}
\