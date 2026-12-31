import json

from toolkit_com import ToolkitComCase


class SnapshotTest(ToolkitComCase):
    def test_snapshot_owner_and_expiry(self):
        owner = self.db.NewObject("Массив")
        query = {"query": "ВЫБРАТЬ 1 КАК Номер", "snapshot": True}

        def page(store):
            cmd = self.epf.ПрочитатьJSON2(json.dumps({"tool": "execute_query", "params": query},
                                                      ensure_ascii=False))
            raw = self.epf.ВыполнитьКомандуНаСервере(cmd)
            if "snapshot_id" in query:
                # The worker must not re-run the query on continuation.
                self.assertEqual(json.loads(self.epf.ЗаписатьJSON2(raw)), {"success": True})
            result = self.epf.СтраницаСнимкаЗапроса(store, cmd.params, raw)
            return json.loads(self.epf.ЗаписатьJSON2(result))

        first = page(owner)
        query["snapshot_id"] = first["snapshot_id"]
        self.assertEqual(page(owner), first)
        self.assertIs(page(self.db.NewObject("Массив"))["success"], False)
        owner.Получить(0).Истекает = 0
        self.assertIs(page(owner)["success"], False)
        self.assertEqual(owner.Количество(), 0)

    def test_calendar_dates_in_snapshot(self):
        query = ('ВЫБРАТЬ ДАТАВРЕМЯ(2024, 2, 29, 23, 59, 59) КАК D, '
                 'ДАТАВРЕМЯ(2024, 3, 1, 0, 0, 0) КАК Midnight, '
                 '"2024-03-01T00:00:00Z" КАК Literal')
        command = {"tool": "execute_query", "params": {"query": query, "limit": 1, "snapshot": True}}
        raw = self.epf.ПрочитатьJSON2(json.dumps(command, ensure_ascii=False))
        result = self.epf.ВыполнитьКомандуНаСервере(raw)
        owner = self.db.NewObject("Массив")
        result = self.epf.СтраницаСнимкаЗапроса(owner, raw.params, result)
        page = json.loads(self.epf.ЗаписатьJSON2(result))
        self.assertTrue(page["snapshot_id"])
        self.assertIs(page["success"], True)
        self.assertEqual(page["data"], [{
            "D": "2024-02-29T23:59:59", "Midnight": "2024-03-01T00:00:00",
            "Literal": "2024-03-01T00:00:00Z",
        }])
