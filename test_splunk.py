from splunk_api import SplunkConnection

spl = SplunkConnection(
    "https://YOUR_SPLUNK_IP:8089",
    "admin",
    "changeme"
)

print(spl.get("/services/server/info"))
