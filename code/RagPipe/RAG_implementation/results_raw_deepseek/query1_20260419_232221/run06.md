Explanation/Reasoning: The user intent is to guarantee sufficient bandwidth and minimize packet loss for VoIP calls, which are critical for real-time communication. In the configuration, the QoS section is populated to reflect this intent by setting the application to "VoIP", protocol to "voip", bandwidth to "100Mbps", and priority to "high" to ensure traffic prioritization. Packet loss is not directly configurable in the provided schema, so it is not included. The ACL and LOGS sections are not relevant to this intent and are left empty.

JSON Configuration:
\json
{
  "intent": "Ensure that VoIP calls are guaranteed a minimum bandwidth of 100Mbps and maintain a packet loss rate below 0.029%.",
  "config": {
    "intent_id": "INT-20260419233058",
    "user_role": "admin",
    "timestamp": "2026-04-19T23:30:58.795693",
    "QOS": {
      "application": "VoIP",
      "protocol": "voip",
      "bandwidth": "100Mbps",
      "priority": "high"
    },
    "ACL": {
      "rules": []
    },
    "LOGS": {
      "filters": []
    }
  }
}
\