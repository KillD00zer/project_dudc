"""
DUDC Secure Token Client (Cloud-Isolated Microservice Edition)
=============================================================
Communicates directly with the secure Modal.com Cloud Service.
Zero cryptographic keys, zero Feistel ciphers, and zero salts reside
on the client generator machine.
STRICTLY ONLINE ONLY: No offline generation, no local fallback.
"""

import json
import urllib.request
from datetime import datetime
from typing import Union, Any, Dict, List, Optional, Tuple

CLOUD_ENDPOINT = "https://killd00zer--dudc-security-service-generate-token-endpoint.modal.run"
CONFIRM_ENDPOINT = "https://killd00zer--dudc-security-service-confirm-issuance-endpoint.modal.run"
OFFICE_API_KEY = "DUDC_DAKAHLIA_OFFICE_SECRET_2026_KEY"
TRIAL_TOKEN = "DUDC-TRIAL-SAMPLE-PREVIEW-000000-000000"
MISSING_DATA_FALLBACK = "لا يوجد بيانات متاحة"


def _clean_text(val: Any, fallback: str = "") -> str:
    """Normalize optional text while respecting missing-data fallback when requested."""
    if val is None:
        return fallback
    s = str(val).strip()
    if not s or s in ("0", "0.0", "None", "nan", "--", "--------"):
        return fallback
    return s


def _parse_receipt_pair(receipt_raw: Any) -> Tuple[int, int]:
    """Extract primary and secondary integer receipt numbers from a receipt string."""
    raw = str(receipt_raw or "").replace(" ", "")
    parts = raw.split("-") if "-" in raw else [raw]
    r1 = 0
    r2 = 0
    try:
        digits1 = "".join(filter(str.isdigit, parts[0]))
        r1 = int(digits1) if digits1 else 0
    except ValueError:
        r1 = 0
    if len(parts) > 1:
        try:
            digits2 = "".join(filter(str.isdigit, parts[1]))
            r2 = int(digits2) if digits2 else 0
        except ValueError:
            r2 = 0
    return r1, r2


def _build_geometry_from_vertices(vertices: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Build RFC 7946 WGS84 Polygon (or Point fallback) geometry from parcel vertices."""
    coords: List[List[float]] = []
    for v in vertices or []:
        if not isinstance(v, dict):
            continue
        try:
            lon = float(v["lon"])
            lat = float(v["lat"])
            coords.append([lon, lat])
        except (KeyError, TypeError, ValueError):
            continue

    if len(coords) >= 3:
        if coords[0] != coords[-1]:
            coords.append(list(coords[0]))
        return {"type": "Polygon", "coordinates": [coords]}
    if len(coords) >= 1:
        return {"type": "Point", "coordinates": coords[0]}
    return None


def build_certificate_geojson_feature(
    parcel: Dict[str, Any],
    token: Optional[str] = None,
    date_val: Any = None,
) -> Dict[str, Any]:
    """
    Convert a DUDC parcel dictionary into a self-contained RFC 7946 GeoJSON Feature.
    Excludes heavy base64 imagery so the online GeoJSON database remains compact.
    """
    p = parcel if isinstance(parcel, dict) else {}
    vertices = p.get("vertices") or []
    geometry = _build_geometry_from_vertices(vertices)

    receipt_raw = _clean_text(p.get("receipt_no"), MISSING_DATA_FALLBACK)
    r1, r2 = _parse_receipt_pair("" if receipt_raw == MISSING_DATA_FALLBACK else receipt_raw)
    if r1 == 0 and p.get("receipt_1"):
        try:
            r1 = int(p.get("receipt_1"))
        except (TypeError, ValueError):
            r1 = 0
    if r2 == 0 and p.get("receipt_2"):
        try:
            r2 = int(p.get("receipt_2"))
        except (TypeError, ValueError):
            r2 = 0

    order_val = _clean_text(p.get("order_no") or p.get("request_no"), MISSING_DATA_FALLBACK)
    deal_val = _clean_text(p.get("deal_type") or p.get("transaction_type"), "إنشاء")
    site_val = _clean_text(p.get("site_desc") or p.get("site_status"), "أرض فضاء")
    bounds = p.get("boundaries") if isinstance(p.get("boundaries"), dict) else {}

    clean_verts = []
    for idx, v in enumerate(vertices):
        if isinstance(v, dict) and "lon" in v and "lat" in v:
            try:
                clean_verts.append({
                    "point_index": int(v.get("point_index", idx + 1)),
                    "lon": float(v["lon"]),
                    "lat": float(v["lat"]),
                })
            except (TypeError, ValueError):
                continue

    clean_segments = []
    for seg in (p.get("segments") or []):
        if isinstance(seg, dict):
            clean_segments.append({
                "from_point": seg.get("from_point"),
                "to_point": seg.get("to_point"),
                "direction": seg.get("direction", ""),
                "direction_name": seg.get("direction_name", ""),
                "neighbor": seg.get("neighbor", ""),
                "length_m": float(seg.get("length_m", 0.0) or 0.0),
                "azimuth_deg": float(seg.get("azimuth_deg", 0.0) or 0.0),
            })

    resolved_token = _clean_text(token or p.get("security_token"), "")
    resolved_date = str(date_val or p.get("date_val") or datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    properties: Dict[str, Any] = {
        "parcel_id": str(p.get("parcel_id", "0")),
        "applicant_name": _clean_text(p.get("applicant_name"), ""),
        "national_id": _clean_text(p.get("national_id"), MISSING_DATA_FALLBACK),
        "receipt_no": receipt_raw,
        "receipt_1": r1,
        "receipt_2": r2,
        "order_no": order_val,
        "request_no": order_val,
        "district": _clean_text(p.get("district"), "المنصورة"),
        "district_id": p.get("district_id"),
        "district_matched": bool(p.get("district_matched", False)),
        "village": _clean_text(p.get("village"), ""),
        "address": _clean_text(p.get("address"), ""),
        "stated_area_m2": float(p.get("stated_area_m2", 0.0) or 0.0),
        "calculated_area_m2": float(p.get("calculated_area_m2", 0.0) or 0.0),
        "area_difference_m2": float(p.get("area_difference_m2", 0.0) or 0.0),
        "perimeter_m": float(p.get("perimeter_m", 0.0) or 0.0),
        "is_area_valid": bool(p.get("is_area_valid", False)),
        "validation_status": _clean_text(p.get("validation_status"), "MANUAL_REVISION"),
        "deal_type": deal_val,
        "transaction_type": deal_val,
        "site_desc": site_val,
        "site_status": site_val,
        "system_officer": _clean_text(p.get("system_officer"), ""),
        "survey_technician": _clean_text(p.get("survey_technician"), ""),
        "date_val": resolved_date,
        "boundaries": {
            "north": _clean_text(bounds.get("north"), ""),
            "south": _clean_text(bounds.get("south"), ""),
            "east": _clean_text(bounds.get("east"), ""),
            "west": _clean_text(bounds.get("west"), ""),
        },
        "segments": clean_segments,
        "vertices": clean_verts,
    }
    if resolved_token:
        properties["security_token"] = resolved_token

    feature: Dict[str, Any] = {
        "type": "Feature",
        "geometry": geometry,
        "properties": properties,
    }
    if resolved_token:
        feature["id"] = resolved_token
    elif properties["parcel_id"]:
        feature["id"] = properties["parcel_id"]

    return feature


def _post_cloud_json(endpoint_url: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Send a JSON POST request to a Modal security endpoint and return parsed JSON."""
    req_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        endpoint_url,
        data=req_bytes,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "DUDC-V4-Generator/1.0",
        },
    )
    with urllib.request.urlopen(req, timeout=15.0) as resp:
        return json.loads(resp.read().decode("utf-8"))


def generate_dudc_token(
    name: str,
    lon: float,
    lat: float,
    lon_2: float = 0.0,
    lat_2: float = 0.0,
    receipt_1: Union[int, str] = 0,
    receipt_2: Union[int, str] = 0,
    center: Union[int, str] = "المنصورة",
    date_val: Any = None,
    system_officer: str = "",
    survey_technician: str = "",
    parcel: Optional[Dict[str, Any]] = None,
    geojson_feature: Optional[Dict[str, Any]] = None,
    **kwargs
) -> str:
    """
    Request security token from DUDC Modal Cloud Microservice via HTTPS JSON API.
    Sends the full GeoJSON Feature alongside compatibility fields.
    Strictly Online Only: Refuses any offline generation to prevent forgery and maintain audit log.
    """
    feature = geojson_feature
    if feature is None and isinstance(parcel, dict):
        parcel_copy = dict(parcel)
        parcel_copy.setdefault("applicant_name", str(name).strip())
        if system_officer:
            parcel_copy["system_officer"] = str(system_officer).strip()
        if survey_technician:
            parcel_copy["survey_technician"] = str(survey_technician).strip()
        if isinstance(center, int) and parcel_copy.get("district_id") is None:
            parcel_copy["district_id"] = center
        feature = build_certificate_geojson_feature(parcel_copy, date_val=date_val)
    elif feature is None:
        feature = build_certificate_geojson_feature(
            {
                "applicant_name": str(name).strip(),
                "receipt_1": int(receipt_1) if receipt_1 else 0,
                "receipt_2": int(receipt_2) if receipt_2 else 0,
                "district": center if isinstance(center, str) else "المنصورة",
                "district_id": center if isinstance(center, int) else None,
                "system_officer": str(system_officer).strip(),
                "survey_technician": str(survey_technician).strip(),
                "vertices": [{"point_index": 1, "lon": float(lon), "lat": float(lat)}],
            },
            date_val=date_val,
        )

    payload = {
        "api_key": OFFICE_API_KEY,
        "geojson": feature,
        "name": str(name).strip(),
        "lon": float(lon),
        "lat": float(lat),
        "receipt_1": int(receipt_1) if receipt_1 else 0,
        "receipt_2": int(receipt_2) if receipt_2 else 0,
        "center": center,
        "date_val": str(date_val) if date_val else None,
        "system_officer": str(system_officer).strip(),
        "survey_technician": str(survey_technician).strip(),
    }

    try:
        res_data = _post_cloud_json(CLOUD_ENDPOINT, payload)
        if res_data.get("success"):
            return res_data.get("token")
        raise RuntimeError(f"Cloud Token Error: {res_data.get('error')}")
    except Exception as e:
        err_msg = (
            f"فشل الاتصال بسيرفر الأمان السحابي DUDC Modal ({e}). "
            "يجب توفر اتصال نشط بالإنترنت لاعتماد وتوليد كود الأمان الرسمي والتسجيل بالسجل المركزي."
        )
        raise RuntimeError(err_msg) from e


def confirm_cloud_issuance(
    token: str,
    parcel: Optional[Dict[str, Any]] = None,
    geojson_feature: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Confirm certificate issuance in Modal cloud audit & GeoJSON ledger for official printing.
    Strictly Online Only: Refuses local confirmation without central audit verification.
    """
    clean_token = str(token).strip()
    feature = geojson_feature
    if feature is None and isinstance(parcel, dict):
        feature = build_certificate_geojson_feature(parcel, token=clean_token)

    payload: Dict[str, Any] = {
        "api_key": OFFICE_API_KEY,
        "token": clean_token,
    }
    if feature is not None:
        payload["geojson"] = feature

    try:
        res_data = _post_cloud_json(CONFIRM_ENDPOINT, payload)
        if not res_data.get("success"):
            raise RuntimeError(f"Cloud Confirmation Error: {res_data.get('error')}")
        return res_data
    except Exception as e:
        err_msg = (
            f"فشل توثيق الشهادة في السجل السحابي الرسمي ({e}). "
            "يتطلب اعتماد الشهادة رسمياً وجود اتصال نشط بالإنترنت لتأكيدها في قاعدة البيانات المركزية."
        )
        raise RuntimeError(err_msg) from e
