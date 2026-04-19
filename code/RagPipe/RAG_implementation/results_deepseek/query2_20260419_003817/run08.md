The user intent is to establish network quality of service (QoS) policies for online lab courses, focusing on ensuring a minimum bandwidth of 10Gbps and a packet loss rate below 0.033%. This configuration prioritizes this application traffic to maintain performance standards and includes logging for monitoring purposes.

\json
{
    "intent": "Configure network quality of service for online lab courses to ensure minimum bandwidth of 10Gbps and packet loss rate below 0.033%.",
    "config": {
        "intent_id": "INT-20241010120000",
        "user_role": "admin",
        "timestamp": "2024-10-10T12:00:00.000000",
        "QOS": {
            "application": "Online Lab Courses",
            "protocol": "http",
            "latency": "",
            "bandwidth": "10Gbps",
            "jitter": "",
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
                    "application": "Online Lab Courses",
                    "time_window": "24h"
                }
            ]
        }
    }
}
\