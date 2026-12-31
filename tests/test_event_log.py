"""Opt-in Windows integration test. Writes synthetic events to a disposable file IB.

Set MCP_TEST_LOG_IB to its directory and MCP_TEST_EPF to the locally built EPF.
Requires pywin32 and a registered V83.COMConnector.
"""
import json
import os
import time
import unittest
import uuid
from datetime import datetime
from decimal import Decimal
from pathlib import Path


@unittest.skipUnless(os.getenv("MCP_TEST_LOG_IB") and os.getenv("MCP_TEST_EPF"),
                     "Needs a disposable local IB and a trusted EPF")
class EventLogTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from win32com.client import Dispatch

        directory = Path(os.environ["MCP_TEST_LOG_IB"]).resolve(strict=True)
        if not (directory / "1Cv8.1CD").is_file() or ";" in str(directory):
            raise ValueError("Expected a file IB directory")
        cls.db = Dispatch("V83.COMConnector").Connect(f'File="{directory}";')
        # COM cannot show a confirmation dialog. Only pass a trusted local build.
        protection = cls.db.NewObject("ОписаниеЗащитыОтОпасныхДействий")
        protection.ПредупреждатьОбОпасныхДействиях = False
        cls.epf = cls.db.ExternalDataProcessors.Create(
            str(Path(os.environ["MCP_TEST_EPF"]).resolve(strict=True)), True, protection)

    def read(self, **args):
        command = self.epf.ПрочитатьJSON2(json.dumps({"tool": "get_event_log", "params": args}))
        result = self.epf.ВыполнитьКомандуНаСервере(command)
        return json.loads(self.epf.ЗаписатьJSON2(result))

    def test_capabilities(self):
        args = self.epf.ПрочитатьJSON2("{}")
        self.assertFalse(self.epf.ПроверитьИНормализоватьАргументыИнструмента("get_capabilities", args))
        cmd = self.epf.ПрочитатьJSON2('{"tool":"get_capabilities","params":{}}')
        result = self.epf.ВыполнитьКомандуНаСервере(cmd)
        data = json.loads(self.epf.ЗаписатьJSON2(result))["data"]
        self.assertTrue(data["toolkit_version"])
        self.assertTrue(data["capabilities"]["get_event_log"]["transaction_id"])
        self.assertEqual(data["capabilities"]["execute_query"]["max_offset"], 1_000_000)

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

    def test_snapshot_json_values(self):
        rows = [
            r'{"Текст":"Лёд\\путь\n\"тест\"","ДаНет":true,"Число":-123456789012345.123456}',
            r'{"Текст":"","ДаНет":false,"Число":0,"Список":[1,{"А":"Б"}]}',
            r'{"Пусто":null,"Список":[null,{"А":null}]}',
            r'{"Строка":"null","Дата":"2024-02-29T23:59:59","Число":0.000000001}',
        ]

        def decode(value):
            return self.epf.ПрочитатьJSON2(json.dumps(value, ensure_ascii=False))

        params = decode({"query": "ВЫБРАТЬ 1", "snapshot": True})
        raw = decode({"success": True, "БуферСнимка": {"Строки": rows, "Схема": ""}})
        page = self.epf.СтраницаСнимкаЗапроса(self.db.NewObject("Массив"), params, raw)
        data = json.loads(self.epf.ЗаписатьJSON2(page), parse_float=Decimal)["data"]
        self.assertEqual(data, [json.loads(row, parse_float=Decimal) for row in rows])
        self.assertIs(data[0]["ДаНет"], True)
        self.assertIs(data[1]["ДаНет"], False)

    def test_query_masking_segments(self):
        uid = "01234567-89ab-cdef-0123-456789abcdef"
        key = uid.replace("-", "")
        email = "a@example.org"
        texts = ["", "[STR-00001]", uid, key, "e1cib/data/Catalog.Test?ref=" + key,
                 email + " [TAG-00042] b@example.org", email, 'Я"\\' + email, key[:-1]]
        pieces = [email + " ", " b@example.org", email, texts[7], texts[8]]
        matches = [[dict(start=start, length=len(value), match=value, category="EMAIL")]
                   for start, value in [(0, email), (1, "b@example.org"), (0, email), (3, email)]] + [[]]

        def run(direct, reply):
            rows = [{"Text": {"Представление": x} if i == 7 else x} for i, x in enumerate(texts)]
            mapping = [{"СтрокаИндекс": i, "ИмяКолонки": "Text",
                        "ТипЗначения": "Представление" if i == 7 else "Строка"}
                       for i in range(len(rows))]
            raw = {"Результат": {"success": True, "data": rows}, "МаппингИндексов": mapping}
            if direct:
                raw["ТекстыЗапросаRegex"] = texts
            else:
                raw["ТекстыJSON"] = json.dumps(texts, ensure_ascii=False)
            ctx = self.epf.ПрочитатьJSON2(json.dumps(raw, ensure_ascii=False))
            self.epf.ПодготовитьЗащищенныйПакетRegex(ctx)
            self.assertEqual(json.loads(ctx.ТекстыКомпонентыJSON), pieces)
            runtime = self.epf.СоздатьКонтекстРантайма(str(uuid.uuid4()), str(uuid.uuid4()), 1, "test")
            self.epf.ПрименитьРезультатRegex(runtime, json.dumps(reply), ctx)
            return json.loads(self.epf.ЗаписатьJSON2(ctx.Результат))

        result = run(True, matches)
        self.assertEqual(result, run(False, matches))
        self.assertTrue(result["success"])
        values = [row["Text"] for row in result["data"]]
        self.assertEqual(values[:5], texts[:5])
        self.assertEqual(values[8], texts[8])
        self.assertRegex(values[6], r"^\[EMAIL-\d+\]$")
        self.assertTrue(values[5].startswith(values[6] + " [TAG-00042] "))
        self.assertEqual(values[7]["Представление"], 'Я"\\' + values[6])
        self.assertNotIn("@", str(values))
        for bad in [matches[:-1]] + [[[dict(matches[0][0], **change)]] + matches[1:]
                                     for change in (dict(start=0.5), dict(start=-1), dict(length=99),
                                                    dict(match="wrong"), dict(category=1))]:
            rejected = run(True, bad)
            self.assertFalse(rejected["success"])
            self.assertNotIn("data", rejected)

    def test_query_page_projection(self):
        def decode(value):
            return self.epf.ПрочитатьJSON2(json.dumps(value, ensure_ascii=False))

        def encode(value):
            return json.loads(self.epf.ЗаписатьJSON2(value))

        uid = "01234567-89ab-cdef-0123-456789abcdef"
        mail = "a@example.org"
        columns = [{"name": "Skip", "anonymization_mode": "force_keep"},
                   {"name": "Text", "anonymization_mode": "default"}, {"name": "Ref"}, {"name": "Id"},
                   {"name": "KeepRef", "reference_presentation_mode": "force_keep"}]

        def run(rows, schema=columns, dictionary=False, direct=True, enabled=True):
            runtime = self.epf.СоздатьКонтекстРантайма(str(uuid.uuid4()), str(uuid.uuid4()), 1, "test")
            runtime.НастройкиТочнойАнонимизации = decode({"Правила": [], "АгрессивныйРежим": False})
            runtime.ПравилаRegex = decode([{"enabled": enabled, "pattern": "a@example", "category": "EMAIL"}])
            if dictionary:
                items = decode([{"ЗначениеНижний": "sample", "ЗначениеОриг": "Sample",
                                 "Категория": "NAME", "Длина": 6}])
                runtime.СловарьАнонимизации = items
                buckets = self.db.NewObject("Соответствие")
                buckets.Вставить("sam", items)
                runtime.БакетИндексСловаря = buckets
                runtime.СловарьПостроен = True
            context = {"Результат": {"success": True, "data": rows, "schema": {"columns": schema}},
                       "ЕстьТекстыДляRegex": False, "МаппингИндексов": [], "ТекстыJSON": "",
                       "ВключённыеПравилаJSON": ""}
            if direct:
                context["ТекстыЗапросаRegex"] = []
            ctx = decode(context)
            self.epf.АнонимизироватьРезультатВстроенный(runtime, ctx.Результат, ctx)
            return encode(ctx)

        ref = {"ТипОбъекта": "СправочникСсылка.Example", "Представление": "ref"}
        rows = [{"Id": uid, "Skip": mail, "Ref": ref, "Text": "Я😀 " + uid + " " + mail, "KeepRef": ref},
                {"Text": "", "Other": mail, "Ref": {"ТипОбъекта": "ПеречислениеСсылка.X", "Представление": mail}},
                {"Text": "[TAG-00042]", "Ref": {"ТипОбъекта": "ПланСчетовСсылка.X", "Представление": mail}}]
        fast = run(rows)
        old = run(rows, direct=False)
        self.assertEqual(fast["Результат"], old["Результат"])
        self.assertEqual(fast["Результат"]["data"], rows)
        # JSON objects in 1C need not enumerate in Python insertion order.
        original = json.loads(old["ТекстыJSON"])
        self.assertCountEqual(original, [uid, "ref", rows[0]["Text"], "", mail, "[TAG-00042]"])
        packed = bool(self.epf.СведенияОВнешнейОбработке().БезопасныйРежим)
        self.assertEqual("ПравилаПакетаV1" in fast, packed)
        if not packed:
            self.assertEqual(fast["ТекстыЗапросаRegex"], original)
        if packed:
            retained = [(t, loc) for t, loc in zip(original, old["МаппингИндексов"])
                        if t not in (uid, "", "[TAG-00042]")]
            self.assertEqual(fast["МаппингИндексов"], [loc for _, loc in retained])
            self.assertEqual(fast["ТекстыЗапросаRegex"], [t for t, _ in retained])
            pieces = [(i, s) for i, (t, _) in enumerate(retained) for s in t.split(uid)]
            self.assertEqual(fast["УчасткиRegex"], [s for _, s in pieces])
            self.assertEqual([x["ИндексТекста"] for x in fast["КартаУчастковRegex"]], [i for i, _ in pieces])
            self.assertFalse(run([{"Id": uid, "Text": "[TAG-00042]"}])["ЕстьТекстыДляRegex"])
        self.assertFalse(run(rows, enabled=False)["ЕстьТекстыДляRegex"])
        for data, rules, dictionary in [
                ([{"Text": "Sample " + mail}], columns, True),
                ([{"Text": "Sample", "Ref": ref}], [{"name": "Text", "anonymization_mode": "force_anonymize"},
                                                    {"name": "Ref", "reference_presentation_mode": "force_anonymize"}], False)]:
            result = run(data, rules, dictionary)
            self.assertEqual(result["Результат"], run(data, rules, dictionary, False)["Результат"])
            row = result["Результат"]["data"][0]
            self.assertNotIn("Sample", row["Text"])
            if dictionary:
                self.assertIn(mail, row["Text"])
                self.assertRegex(row["Text"], r"^\[NAME-\d+\] ")
                if packed:
                    self.assertEqual(result["УчасткиRegex"], [" " + mail])
            else:
                self.assertNotEqual(row["Ref"]["Представление"], "ref")

    def test_query_response_json(self):
        bsp = bool(self.epf.СведенияОВнешнейОбработке().БезопасныйРежим)

        def check(value, simple):
            old = self.epf.ЗаписатьJSON2(value)
            new = self.epf.ЗаписатьОтветЗапросаJSON(value)
            def parsed(raw):
                return json.loads(raw, parse_float=Decimal)
            self.assertEqual(parsed(old), parsed(new))
            self.assertEqual(self.epf.ЗаписатьJSON2(value), old)
            if simple and bsp:
                self.assertNotIn("\n", new)  # compact platform writer actually ran
            else:
                self.assertEqual(new, old)
            return parsed(new)

        def query(fields):
            cmd = {"tool": "execute_query", "params": {"query": "ВЫБРАТЬ " + fields, "include_schema": True}}
            return self.epf.ВыполнитьКомандуНаСервере(self.epf.ПрочитатьJSON2(json.dumps(cmd, ensure_ascii=False)))

        result = query("ДАТАВРЕМЯ(2024,2,29,23,59,59) КАК D, ДАТАВРЕМЯ(2024,3,1) КАК Midnight, "
                       "-123456789012345.123456 КАК N, 0.000000001 КАК Small, ИСТИНА КАК Yes")
        row = check(result, True)["data"][0]
        self.assertEqual(row["D"], "2024-02-29T23:59:59")
        self.assertEqual(row["Midnight"], "2024-03-01T00:00:00")
        self.assertIs(row["Yes"], True)
        self.assertEqual(row["N"], Decimal("-123456789012345.123456"))
        self.assertEqual(row["Small"], Decimal("0.000000001"))
        check(query("ДАТАВРЕМЯ(1,1,1) КАК D"), False)
        # The query layer normalizes SQL NULL before the response is serialized.
        self.assertEqual(check(query("NULL КАК EmptyField"), True)["data"][0]["EmptyField"], "")

        def response(data, simple=True, **extra):
            obj = dict(success=True, data=data, base="test", connection_id="id", **extra)
            return check(self.epf.ПрочитатьJSON2(json.dumps(obj, ensure_ascii=False)), simple)

        text = 'Ёж😀 "a"\\path\r\n\t\b\f </script> [MAIL-00001] 2024-03-01T00:00:00Z'
        self.assertEqual(response([{"Text": text, "V": False, "N": 0}])["data"][0]["Text"], text)
        response([], schema={"columns": []})
        response([{"X": "first"}, {"X": {"Nested": "second"}}], False)
        response([{"X": ["complex"]}], False)
        response([{"X": 1}], False, other=None)
        check(self.epf.ПрочитатьJSON2('{"success":false,"error":"test"}'), False)

    def test_page_classification_cache(self):
        def decode(value):
            return self.epf.ПрочитатьJSON2(json.dumps(value, ensure_ascii=False))

        def encode(value):
            return json.loads(self.epf.ЗаписатьJSON2(value))

        uid = "01234567-89ab-cdef-0123-456789abcdef"
        runtime = self.epf.СоздатьКонтекстРантайма(str(uuid.uuid4()), str(uuid.uuid4()), 1, "test")
        runtime.НастройкиТочнойАнонимизации = decode({"Правила": [], "АгрессивныйРежим": False})
        runtime.ПравилаRegex = decode([{"enabled": True, "pattern": "example", "category": "TAG"}])
        packed = bool(self.epf.СведенияОВнешнейОбработке().БезопасныйРежим)

        def project(values, keep):
            # Two columns with the same input but different policies. Swap them on the next page.
            cols = [{"name": k, "anonymization_mode": "force_keep" if k == keep else "default"}
                    for k in ("LeftText", "RightText")]
            rows = [{"LeftText": t, "RightText": t} for t in values]
            ctx = decode({"Результат": {"success": True, "schema": {"columns": cols}, "data": rows},
                          "ТекстыЗапросаRegex": [], "ЕстьТекстыДляRegex": False,
                          "МаппингИндексов": [], "ВключённыеПравилаJSON": "", "ТекстыJSON": ""})
            self.epf.АнонимизироватьРезультатВстроенный(runtime, ctx.Результат, ctx)
            self.epf.ПодготовитьЗащищенныйПакетRegex(ctx)
            page = encode(ctx)
            self.assertEqual(page["Результат"]["data"], rows)
            self.assertNotIn("КешДиапазонов", page)
            reference = decode({"ТекстыЗапросаRegex": values})
            self.epf.ПодготовитьЗащищенныйПакетRegex(reference)
            plain = encode(reference)
            self.assertEqual(page["УчасткиRegex"], plain["УчасткиRegex"])
            expected = [(p["ИндексТекста"], p["Смещение"]) for p in plain["КартаУчастковRegex"]]
            mapping = page["МаппингИндексов"]
            actual = [(mapping[p["ИндексТекста"]]["СтрокаИндекс"], p["Смещение"])
                      for p in page["КартаУчастковRegex"]]
            self.assertEqual(actual, expected)
            self.assertTrue(all(x["ИмяКолонки"] != keep for x in mapping))
            if packed:
                self.assertNotIn(uid, page["УчасткиRegex"])
                self.assertNotIn(uid, page["УчасткиСтрокаV1"].replace("z" + uid, ""))
            return page["УчасткиRegex"]

        mixed = "Я😀 " + uid + " test@example.org [TAG-00042] end"
        link = "e1cib/data/Catalog.Example?ref=" + "a" * 32
        values = [uid, uid.upper(), mixed, "", link, link + "!", "[TAG-00042]", "[tag-00042]",
                  mixed + " ", mixed.replace("Я", "я"), "x" * 256, "y" * 257, "[A-00001]!" * 17,
                  "b" * 32, "b" * 31 + "z", "z" + uid, mixed, uid, "last"]
        first = project(values * 3, "LeftText")
        self.assertEqual(first, project(values * 3, "RightText"))
        self.assertEqual(first.count(" end"), 9)
        self.assertIn(" end ", first)
        self.assertIn("b" * 31 + "z", first)
        # One page with more distinct candidates than the cache can retain.
        many = [str(uuid.UUID(int=i)) for i in range(1, 4100)]
        self.assertEqual(project(many + [mixed, mixed, many[0]], "RightText"),
                         ["Я😀 ", " test@example.org ", " end"] * 2)

    def test_packed_query_masks_only_available_segments(self):
        uid = "01234567-89ab-cdef-0123-456789abcdef"
        mail = "a@example.org"
        prefix = 'Я😀:\x1f"\\'
        texts = ["", uid, "[TAG-00042]", prefix + mail + " " + uid + " " + mail, "z" * 1001]

        def field(value):
            return f"{len(value.encode('utf-16-le')) // 2}:{value}"

        def run(change=None):
            rows = [{"Text": text} for text in texts]
            mapping = [{"СтрокаИндекс": i, "ИмяКолонки": "Text", "ТипЗначения": "Строка"}
                       for i in range(len(rows))]
            raw = {"Результат": {"success": True, "data": rows}, "МаппингИндексов": mapping,
                   "ТекстыЗапросаRegex": texts,
                   "ПравилаПакетаV1": [{"pattern": r"\S+@\S+", "category": "EMAIL"}]}
            ctx = self.epf.ПрочитатьJSON2(json.dumps(raw, ensure_ascii=False))
            self.epf.ПодготовитьЗащищенныйПакетRegex(ctx)
            parts = [prefix + mail + " ", " " + mail, texts[-1]]
            self.assertEqual(ctx.УчасткиСтрокаV1, "T1:" + field(ctx.НомерПакетаV1) + "3:" +
                             "".join(map(field, parts)))
            self.assertEqual(ctx.ПравилаСтрокаV1, "R1:1:" + field(r"\S+@\S+") + field("EMAIL"))
            hit = dict(start=len(prefix.encode("utf-16-le")) // 2, length=len(mail),
                       match=mail, category="EMAIL")
            answer = [1, ctx.НомерПакетаV1, 3, [[0, [hit]], [1, [dict(hit, start=1)]]], 2]
            if change:
                change(answer, hit)
            runtime = self.epf.СоздатьКонтекстРантайма(str(uuid.uuid4()), str(uuid.uuid4()), 1, "test")
            self.epf.ПрименитьРезультатRegex(runtime, json.dumps(answer), ctx)
            return json.loads(self.epf.ЗаписатьJSON2(ctx.Результат))

        ok = run()
        self.assertTrue(ok["success"])
        values = [row["Text"] for row in ok["data"]]
        self.assertEqual(values[:3], texts[:3])
        self.assertEqual(values[-1], texts[-1])
        self.assertTrue(values[3].startswith(prefix + "[EMAIL-"))
        self.assertEqual(values[3].count("[EMAIL-"), 2)
        self.assertIn(uid, values[3])
        self.assertNotIn("@", values[3])
        for key, change in {
            "version": lambda a, h: a.__setitem__(0, 2),
            "id": lambda a, h: a.__setitem__(1, uid),
            "count": lambda a, h: a.__setitem__(2, 4),
            "short": lambda a, h: a.pop(),
            "missing": lambda a, h: a[3].pop(),
            "duplicate": lambda a, h: a[3][1].__setitem__(0, 0),
            "out-of-range": lambda a, h: a[3][1].__setitem__(0, 3),
            "fraction": lambda a, h: a[3][0].__setitem__(0, 0.5),
            "reverse": lambda a, h: a[3].reverse(),
            "overlap": lambda a, h: (a[3][0][1].append(h), a.__setitem__(4, 3)),
            "category": lambda a, h: h.update(category="OTHER"),
            "content": lambda a, h: h.update(match="b@example.org"),
            "bounds": lambda a, h: h.update(length=30),
        }.items():
            with self.subTest(key=key):
                error = run(change)
                self.assertFalse(error["success"])
                self.assertNotIn("data", error)

    def test_diagnostics_preset(self):
        profile = json.loads(self.epf.ЗаписатьJSON2(self.epf.НастройкиДиагностикиMCP()))
        self.assertEqual(profile["transport"], "embedded")
        self.assertEqual(set(profile["tools"]), {"execute_query", "get_metadata", "get_event_log"})
        for key in ("allow_write", "allow_privileged", "deanonymization_api_enabled"):
            self.assertIs(profile[key], False)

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

    def test_same_second(self):
        prefix = "ToolkitTest." + uuid.uuid4().hex[:8] + "."
        events = [prefix + suffix for suffix in "ABC"]
        while time.time() % 1 > 0.2:
            time.sleep(0.02)
        start = datetime.now().isoformat(timespec="seconds")
        for event in events:
            self.db.ЗаписьЖурналаРегистрации(event)
        time.sleep(1)
        args = dict(events=events, start_date=start, end_date=datetime.now().isoformat(timespec="seconds"))
        full = self.read(**args)
        self.assertEqual([x["event"] for x in full["data"]], events)
        self.assertEqual(len({x["date"] for x in full["data"]}), 1)
        self.assertTrue(all(x["transaction_id"] is None for x in full["data"]))
        for index, event in enumerate(events):
            page = self.read(limit=1, **args)
            self.assertEqual([x["event"] for x in page["data"]], [event])
            self.assertEqual(page["next_same_second_offset"], index + 1)
            self.assertIs(page["has_more"], index < 2)
            args.update(start_date=page["last_date"], same_second_offset=index + 1)
        self.assertEqual(self.read(**args)["data"], [])
        args["same_second_offset"] = 4
        self.assertIs(self.read(**args)["success"], False)

    def test_transactions(self):
        event = "ToolkitTest.Tx" + uuid.uuid4().hex[:8]
        for commit in (True, False):
            self.db.НачатьТранзакцию()
            try:
                for _ in range(2):
                    self.db.ЗаписьЖурналаРегистрации(
                        event, self.db.УровеньЖурналаРегистрации.Информация, None, None, "test",
                        self.db.РежимТранзакцииЗаписиЖурналаРегистрации.Транзакционная)
            finally:
                if commit:
                    self.db.ЗафиксироватьТранзакцию()
                else:
                    self.db.ОтменитьТранзакцию()
        time.sleep(1)
        rows = self.read(events=[event])["data"]
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(x["transaction_id"] for x in rows))
        self.assertEqual(len({x["transaction_id"] for x in rows}), 2)
        for status in ("Committed", "RolledBack"):
            ids = [x["transaction_id"] for x in rows if x["transaction_status"] == status]
            self.assertEqual(len(ids), 2)
            self.assertEqual(ids[0], ids[1])
