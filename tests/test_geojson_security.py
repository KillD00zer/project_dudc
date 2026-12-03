import json
import os
import sys
import unittest
from unittest.mock import patch

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DUDC_V3_DIR = os.path.join(BASE_DIR, "DUDC V3")
if DUDC_V3_DIR not in sys.path:
    sys.path.insert(0, DUDC_V3_DIR)

from core_gis.security import (
    MISSING_DATA_FALLBACK,
    build_certificate_geojson_feature,
    confirm_cloud_issuance,
    generate_dudc_token,
)


def _sample_parcel():
    return {
        "parcel_id": "101",
        "applicant_name": "أحمد محمد إبراهيم",
        "national_id": "",
        "receipt_no": "104523-104524",
        "order_no": "5501",
        "district": "طلخا",
        "district_id": 1,
        "district_matched": True,
        "village": "ميت عنتر",
        "address": "شارع البحر",
        "stated_area_m2": 200.0,
        "calculated_area_m2": 200.5,
        "area_difference_m2": 0.5,
        "perimeter_m": 56.6,
        "is_area_valid": True,
        "validation_status": "PASS",
        "deal_type": "إنشاء",
        "site_desc": "أرض فضاء",
        "system_officer": "شريف محمد",
        "survey_technician": "محمد ابراهيم بدير",
        "croquis_base64": "data:image/png;base64,FAKE",
        "satellite_base64": "data:image/jpeg;base64,FAKE",
        "boundaries": {"north": "شارع", "south": "جار", "east": "جار", "west": "ترعة"},
        "vertices": [
            {"point_index": 1, "lon": 31.381790, "lat": 31.051135},
            {"point_index": 2, "lon": 31.381990, "lat": 31.051135},
            {"point_index": 3, "lon": 31.381990, "lat": 31.050955},
            {"point_index": 4, "lon": 31.381790, "lat": 31.050955},
        ],
        "segments": [
            {"from_point": 1, "to_point": 2, "direction": "north", "length_m": 19.0, "azimuth_deg": 90.0},
        ],
    }


class TestGeoJSONSecurityClient(unittest.TestCase):
    def test_build_geojson_feature_polygon_and_no_base64(self):
        parcel = _sample_parcel()
        feat = build_certificate_geojson_feature(parcel, token="DUDC-TEST-TOKEN")

        self.assertEqual(feat["type"], "Feature")
        self.assertEqual(feat["id"], "DUDC-TEST-TOKEN")
        self.assertEqual(feat["geometry"]["type"], "Polygon")

        ring = feat["geometry"]["coordinates"][0]
        self.assertEqual(len(ring), 5)
        self.assertEqual(ring[0], ring[-1])

        props = feat["properties"]
        self.assertNotIn("croquis_base64", props)
        self.assertNotIn("satellite_base64", props)
        self.assertEqual(props["national_id"], MISSING_DATA_FALLBACK)
        self.assertEqual(props["receipt_1"], 104523)
        self.assertEqual(props["receipt_2"], 104524)
        self.assertEqual(props["security_token"], "DUDC-TEST-TOKEN")
        self.assertEqual(props["boundaries"]["north"], "شارع")
        self.assertEqual(props["stated_area_m2"], 200.0)

    def test_generate_and_confirm_send_geojson_payload(self):
        parcel = _sample_parcel()
        captured = []

        def fake_post(url, payload):
            captured.append((url, payload))
            return {"success": True, "token": "DUDC-AAAAAA-BBBBBB-CCCCCC-DDDDDD-EEEEEE-FFFFFF"}

        with patch("core_gis.security._post_cloud_json", side_effect=fake_post):
            tok = generate_dudc_token(
                name=parcel["applicant_name"],
                lon=31.381790,
                lat=31.051135,
                receipt_1=104523,
                receipt_2=104524,
                center=1,
                parcel=parcel,
            )
            self.assertTrue(tok.startswith("DUDC-"))
            confirm_cloud_issuance(tok, parcel=parcel)

        self.assertEqual(len(captured), 2)
        gen_payload = captured[0][1]
        conf_payload = captured[1][1]
        self.assertIn("geojson", gen_payload)
        self.assertEqual(gen_payload["geojson"]["geometry"]["type"], "Polygon")
        self.assertEqual(gen_payload["geojson"]["properties"]["order_no"], "5501")
        self.assertIn("geojson", conf_payload)
        self.assertEqual(conf_payload["geojson"]["properties"]["security_token"], tok)


if __name__ == "__main__":
    unittest.main()

