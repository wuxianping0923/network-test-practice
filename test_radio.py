import csv
import unittest
from radio_trial import parse_radio
from radio_report import render_radio
from review import ROOT


class RadioTests(unittest.TestCase):
    def test_signal_percent_is_not_rssi(self):
        with self.assertRaises(ValueError):
            parse_radio("BSSID : example\nSignal : 95%\nChannel : 149")

    def test_chinese_fields(self):
        ap, row = parse_radio("BSSID : example\nRssi : -63\n信道 : 36\n接收速率 (Mbps) : 500")
        self.assertEqual((ap, row["rssi_dbm"], row["channel"], row["rx_mbps"]), ("example", -63, 36, 500))

    def test_report_and_no_replies(self):
        with (ROOT / "radio-samples.csv").open(encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 20)
        self.assertIn("4.50 ms", render_radio(rows))
        for row in rows:
            row.update(status="TimedOut", rtt_ms="")
        self.assertIn("100.0%", render_radio(rows))
