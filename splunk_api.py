import requests
import urllib3
import xml.etree.ElementTree as ET

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class SplunkConnection:
    def __init__(self, host, username, password):
        self.host = host.rstrip("/")
        self.username = username
        self.password = password
        self.session_key = self.login()

    # ---------------- LOGIN ----------------
    def login(self):
        url = f"{self.host}/services/auth/login"
        data = {
            "username": self.username,
            "password": self.password
        }

        r = requests.post(url, data=data, verify=False)

        if r.status_code != 200:
            raise Exception("Splunk login failed")

        try:
            return r.text.split("<sessionKey>")[1].split("</sessionKey>")[0]
        except:
            raise Exception("Unable to parse Splunk session key")

    # ---------------- GENERIC GET ----------------
    def get(self, endpoint):
        url = f"{self.host}{endpoint}"
        headers = {"Authorization": f"Splunk {self.session_key}"}

        r = requests.get(url, headers=headers, verify=False)

        if r.status_code != 200:
            raise Exception(f"Splunk API error: {r.status_code}")

        return r.text

    # ---------------- CONF FETCH HELPERS ----------------
    def get_inputs(self):
        return self.get("/services/properties/inputs")

    def get_props(self):
        return self.get("/services/properties/props")

    def get_transforms(self):
        return self.get("/services/properties/transforms")

    def get_indexes(self):
        return self.get("/services/data/indexes")


# ---------------- XML → CONF PARSER ----------------
def xml_to_conf(xml_text):
    """
    Convert Splunk REST XML into readable .conf format
    """

    try:
        root = ET.fromstring(xml_text)

        ATOM = "{http://www.w3.org/2005/Atom}"
        SPLUNK = "{http://dev.splunk.com/ns/rest}"

        output = []

        for entry in root.findall(f"{ATOM}entry"):

            title = entry.find(f"{ATOM}title")
            if title is None:
                continue

            stanza = title.text.strip()
            output.append(f"\n{stanza}")

            content = entry.find(f"{ATOM}content")
            if content is None:
                continue

            for key in content.findall(f".//{SPLUNK}key"):
                name = key.attrib.get("name")
                value = key.text if key.text else ""
                output.append(f"{name} = {value}")

        return "\n".join(output)

    except Exception as e:
        return f"XML PARSE ERROR: {str(e)}"