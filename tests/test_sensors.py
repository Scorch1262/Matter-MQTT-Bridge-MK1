import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bridge.sensors import analyse_node, slugify, topic_part  # noqa: E402


def vals(dev):
    return {v["key"]: v["value"] for v in dev["values"]}


class SensorTests(unittest.TestCase):
    def test_umrechnungen(self):
        node = {"node_id": 7, "available": True, "attributes": {
            "0/40/3": "Sensor", "1/1026/0": 2143, "1/1029/0": 5481, "1/1027/0": 1013,
            "2/1024/0": 23011, "2/1030/0": 1, "1/47/12": 171, "1/47/11": 2950,
            "3/1026/0": -512, "4/1024/0": 0}}
        d = analyse_node(node)
        self.assertEqual(len(d), 1)
        v = vals(d[0])
        self.assertEqual(v["temperatur_1"], 21.4)
        self.assertEqual(v["temperatur_3"], -5.1)
        self.assertEqual(v["luftfeuchte"], 54.8)
        self.assertEqual(v["luftdruck"], 1013)
        self.assertEqual(v["helligkeit_2"], 200)   # 10^((23011-1)/10000) ≈ 199,9
        self.assertEqual(v["helligkeit_4"], 0)
        self.assertIs(v["anwesenheit"], True)
        self.assertEqual(v["batterie"], 86)        # 171 / 2 = 85,5 → 86
        self.assertEqual(v["batteriespannung"], 2.95)

    def test_null_werte(self):
        d = analyse_node({"node_id": 1, "attributes": {"1/1026/0": None, "1/1029/0": "x"}})
        v = vals(d[0])
        self.assertIsNone(v["temperatur"])
        self.assertIsNone(v["luftfeuchte"])

    def test_reihenfolge_batterie_zuletzt(self):
        d = analyse_node({"node_id": 1, "attributes": {"1/47/12": 200, "1/1029/0": 5000, "1/1026/0": 2000}})
        self.assertEqual([v["key"] for v in d[0]["values"]], ["temperatur", "luftfeuchte", "batterie"])

    def test_bridge_teilgeraete(self):
        node = {"node_id": 2, "available": True, "attributes": {
            "0/40/3": "Hub", "0/29/3": [1, 2, 3],
            "1/29/0": [{"0": 14, "1": 1}], "1/29/3": [2, 3],
            "2/57/5": "Fenster", "2/57/17": True, "2/29/0": [{"deviceType": 21, "revision": 1}], "2/69/0": True,
            "3/57/3": "Leck", "3/57/17": False, "3/29/3": [4],
            "4/29/0": [{"0": 67, "1": 1}], "4/69/0": False}}
        d = {x["id"]: x for x in analyse_node(node)}
        self.assertEqual(set(d), {"n2e2", "n2e3"})
        self.assertEqual(d["n2e2"]["name_auto"], "Fenster")
        self.assertEqual(vals(d["n2e2"]), {"kontakt": True})
        self.assertEqual(vals(d["n2e3"]), {"wasser": False})
        self.assertTrue(d["n2e2"]["available"])
        self.assertFalse(d["n2e3"]["available"])  # Reachable = False

    def test_energie_struct_beide_formen(self):
        for s in ({"0": 12_345_000_000}, {"energy": 12_345_000_000}):
            d = analyse_node({"node_id": 1, "attributes": {"2/145/1": s, "2/144/8": 61250}})
            v = vals(d[0])
            self.assertEqual(v["energie"], 12345.0)
            self.assertEqual(v["leistung"], 61.2)

    def test_enum_texte(self):
        d = analyse_node({"node_id": 1, "attributes": {"1/91/0": 4, "1/92/1": 2}})
        v = vals(d[0])
        self.assertEqual(v["luftqualitaet"], "schlecht")
        self.assertEqual(v["rauch"], "kritisch")

    def test_unbekannte_attribute_stoeren_nicht(self):
        d = analyse_node({"node_id": 3, "attributes": {"kaputt": 1, "1/9999/0": 5, "0/40/5": "Mein Label"}})
        self.assertEqual(d[0]["name_auto"], "Mein Label")
        self.assertEqual(d[0]["values"], [])

    def test_slug_und_topic(self):
        self.assertEqual(slugify("Fenster Küche / Süd"), "fenster-kueche-sued")
        self.assertEqual(slugify("   "), "geraet")
        self.assertEqual(topic_part("/haus//eg/#+/"), "haus/eg")


if __name__ == "__main__":
    unittest.main()
