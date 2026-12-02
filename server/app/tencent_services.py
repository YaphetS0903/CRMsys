import base64
import hashlib
import hmac
import json
import time
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .config import (
    TENCENT_MAP_KEY,
    TENCENT_OCR_REGION,
    TENCENT_SECRET_ID,
    TENCENT_SECRET_KEY,
)


def _sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _hmac_sha256(key: bytes, value: str) -> bytes:
    return hmac.new(key, value.encode("utf-8"), hashlib.sha256).digest()


def _tc3_post(service: str, host: str, action: str, version: str, payload: dict) -> dict:
    if not TENCENT_SECRET_ID or not TENCENT_SECRET_KEY:
        raise ValueError("名片识别尚未配置腾讯云 SecretId 和 SecretKey")

    timestamp = int(time.time())
    date = datetime.fromtimestamp(timestamp, timezone.utc).strftime("%Y-%m-%d")
    payload_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    canonical_headers = (
        "content-type:application/json; charset=utf-8\n"
        f"host:{host}\n"
        f"x-tc-action:{action.lower()}\n"
    )
    signed_headers = "content-type;host;x-tc-action"
    canonical_request = "\n".join([
        "POST", "/", "", canonical_headers, signed_headers, _sha256_hex(payload_json)
    ])
    credential_scope = f"{date}/{service}/tc3_request"
    string_to_sign = "\n".join([
        "TC3-HMAC-SHA256", str(timestamp), credential_scope, _sha256_hex(canonical_request)
    ])
    secret_date = _hmac_sha256(("TC3" + TENCENT_SECRET_KEY).encode("utf-8"), date)
    secret_service = _hmac_sha256(secret_date, service)
    secret_signing = _hmac_sha256(secret_service, "tc3_request")
    signature = hmac.new(secret_signing, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()
    authorization = (
        "TC3-HMAC-SHA256 "
        f"Credential={TENCENT_SECRET_ID}/{credential_scope}, "
        f"SignedHeaders={signed_headers}, Signature={signature}"
    )
    request = Request(
        f"https://{host}",
        data=payload_json.encode("utf-8"),
        method="POST",
        headers={
            "Authorization": authorization,
            "Content-Type": "application/json; charset=utf-8",
            "Host": host,
            "X-TC-Action": action,
            "X-TC-Version": version,
            "X-TC-Timestamp": str(timestamp),
            "X-TC-Region": TENCENT_OCR_REGION,
        },
    )
    try:
        with urlopen(request, timeout=25) as response:
            result = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")
        raise ValueError(f"腾讯云 OCR 请求失败：{detail or exc.reason}") from exc
    except URLError as exc:
        raise ValueError(f"无法连接腾讯云 OCR：{exc.reason}") from exc

    response = result.get("Response", {})
    if response.get("Error"):
        error = response["Error"]
        raise ValueError(f"腾讯云 OCR 识别失败：{error.get('Message') or error.get('Code')}")
    return response


def business_card_ocr(image_bytes: bytes) -> dict:
    response = _tc3_post(
        service="ocr",
        host="ocr.tencentcloudapi.com",
        action="BusinessCardOCR",
        version="2018-11-19",
        payload={"ImageBase64": base64.b64encode(image_bytes).decode("ascii")},
    )
    fields = {
        str(item.get("Name", "")).strip(): str(item.get("Value", "")).strip()
        for item in response.get("BusinessCardInfos", [])
        if item.get("Name") and item.get("Value")
    }

    def pick(*names):
        for name in names:
            for key, value in fields.items():
                normalized = key.lower().replace(" ", "")
                if normalized == name.lower().replace(" ", ""):
                    return value
        for name in names:
            for key, value in fields.items():
                if name.lower().replace(" ", "") in key.lower().replace(" ", ""):
                    return value
        return ""

    return {
        "customer_name": pick("公司", "公司名称", "单位", "company", "organization"),
        "contact_name": pick("姓名", "name"),
        "title": pick("职务", "职位", "头衔", "title"),
        "mobile": pick("手机", "手机号", "移动电话", "mobile", "cell"),
        "phone": pick("电话", "座机", "tel", "telephone"),
        "email": pick("邮箱", "电子邮箱", "email"),
        "raw_fields": fields,
    }


def reverse_geocode(latitude: float, longitude: float) -> dict:
    coordinates = f"{latitude:.6f},{longitude:.6f}"
    if not TENCENT_MAP_KEY:
        return {"address": f"GPS：{coordinates}", "coordinates": coordinates, "resolved": False}

    query = urlencode({"location": coordinates, "key": TENCENT_MAP_KEY, "get_poi": 0})
    try:
        with urlopen(f"https://apis.map.qq.com/ws/geocoder/v1/?{query}", timeout=15) as response:
            result = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, ValueError):
        return {"address": f"GPS：{coordinates}", "coordinates": coordinates, "resolved": False}

    address = (result.get("result") or {}).get("address")
    return {
        "address": address or f"GPS：{coordinates}",
        "coordinates": coordinates,
        "resolved": bool(address),
    }
