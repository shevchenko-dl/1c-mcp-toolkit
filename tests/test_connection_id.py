import json
import uuid

from toolkit_com import ToolkitComCase


class ConnectionIdTest(ToolkitComCase):
    def test_connection_marker(self):
        source = {"Включен": False, "База": None}
        markers = [str(uuid.uuid4()), str(uuid.uuid4())]
        for marker in (markers[0], markers[0], markers[1]):
            source["ИдПодключения"] = marker
            context = self.epf.ПрочитатьJSON2(json.dumps({"ИсточникОтвета": source}, ensure_ascii=False))
            result = self.epf.ПрочитатьJSON2('{"success":true,"connection_id":"stale","base":"old"}')
            tagged = self.epf.РезультатСИсточникомБазы(result, context)
            body = json.loads(self.epf.ЗаписатьJSON2(tagged))
            self.assertEqual(body, {"success": True, "connection_id": marker})
            wire = json.loads(self.epf.ЗаписатьJSON2(self.epf.СформироватьСодержимоеToolsCall(tagged)))
            self.assertEqual(json.loads(wire["content"][0]["text"])["connection_id"], marker)
