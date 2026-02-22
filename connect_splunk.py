from splunk_api import SplunkConnection, xml_to_conf
import getpass

print("\n=== Splunk Connection Test ===\n")

# ---- User input ----
host = input("Enter Splunk URL (example: https://10.10.10.25:8089): ").strip()
username = input("Enter Username: ").strip()
password = getpass.getpass("Enter Password: ")

try:
    print("\nConnecting to Splunk...\n")

    # Login
    spl = SplunkConnection(host, username, password)
    print("Login successful ✅\n")

    # ---- Server Info ----
    print("Fetching server info...\n")
    info = spl.get("/services/server/info")

    print("Connected to Splunk!\n")
    print("---- SERVER INFO (partial) ----\n")
    print(info[:500])

    # ---- Fetch inputs.conf ----
    print("\nFetching inputs configuration...\n")
    inputs_xml = spl.get_inputs()

    inputs_conf = xml_to_conf(inputs_xml)

    if len(inputs_conf.strip()) > 0:
        print("inputs.conf retrieved and parsed successfully ✅\n")
        print("---- Parsed inputs.conf ----\n")
        print(inputs_conf[:1200])
    else:
        print("No monitor inputs found or insufficient permissions.")

except Exception as e:
    print("\n❌ Connection failed:")
    print(str(e))