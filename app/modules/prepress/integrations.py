from __future__ import annotations

import base64
from datetime import datetime, timezone
from typing import Any

import httpx


def mask_secret(val: str | None) -> str | None:
    if not val:
        return None
    s = val.strip()
    if len(s) <= 8:
        return "****"
    return f"{s[:4]}...{s[-4:]}"


def build_label_design_prompt(
    *,
    product_title: str,
    customer_name: str,
    spec: dict[str, Any],
    custom_prompt: str | None = None,
) -> str:
    cyl = spec.get("cylinder_length_mm", "-")
    wid = spec.get("paper_width_mm", "-")
    mat = spec.get("material_type", "کاغذ گلاسه")
    foil = spec.get("foil_type", "ندارد")
    uv = spec.get("uv_type", "ندارد")
    color_ref = spec.get("color_match_reference", "")
    parts = [
        f"Professional commercial roll label packaging design for product '{product_title}' (brand/customer: '{customer_name}').",
        f"Label dimensions: {wid}mm width x {cyl}mm length, printed on {mat}.",
    ]
    if foil and foil != "ندارد":
        parts.append(f"Include metallic hot-foil accents ({foil}).")
    if uv and uv != "ندارد":
        parts.append(f"Include selective spot UV varnish highlights ({uv}).")
    if color_ref:
        parts.append(f"Color palette guidance: {color_ref}.")
    if custom_prompt and custom_prompt.strip():
        parts.append(f"Designer instructions: {custom_prompt.strip()}")
    parts.append("Clean, print-ready flat front label artwork mockup, sharp typography, balanced layout, high contrast.")
    return " ".join(parts)


async def generate_ai_label_concept(
    *,
    provider: str,
    api_key: str,
    prompt: str,
) -> tuple[str, str]:
    """Calls OpenAI (ChatGPT/DALL-E) or Google AI Studio (Imagen/Gemini) and returns (image_data_url, model_used)."""
    async with httpx.AsyncClient(timeout=60.0) as client:
        if provider == "OPENAI":
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
            # Try gpt-image-1 first, fall back to dall-e-3 if unavailable on the account
            for model in ("gpt-image-1", "dall-e-3"):
                body: dict[str, Any] = {
                    "model": model,
                    "prompt": prompt,
                    "n": 1,
                    "size": "1024x1024",
                }
                if model == "dall-e-3":
                    body["response_format"] = "b64_json"
                resp = await client.post("https://api.openai.com/v1/images/generations", headers=headers, json=body)
                if resp.status_code == 200:
                    data = resp.json()
                    item = (data.get("data") or [{}])[0]
                    if item.get("b64_json"):
                        return f"data:image/png;base64,{item['b64_json']}", f"OpenAI ({model})"
                    if item.get("url"):
                        return str(item["url"]), f"OpenAI ({model})"
            raise RuntimeError(f"OpenAI API error ({resp.status_code}): {resp.text[:300]}")

        # GOOGLE_AI_STUDIO
        imagen_url = f"https://generativelanguage.googleapis.com/v1beta/models/imagen-3.0-generate-002:predict?key={api_key}"
        imagen_body = {
            "instances": [{"prompt": prompt}],
            "parameters": {"sampleCount": 1, "aspectRatio": "1:1"},
        }
        resp = await client.post(imagen_url, json=imagen_body)
        if resp.status_code == 200:
            preds = resp.json().get("predictions") or []
            if preds and preds[0].get("bytesBase64Encoded"):
                b64 = preds[0]["bytesBase64Encoded"]
                return f"data:image/png;base64,{b64}", "Google AI Studio (Imagen 3)"

        # Fallback to Gemini 2.0 Flash generating a clean SVG vector label concept
        gemini_url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={api_key}"
        svg_prompt = (
            f"Create a clean, vibrant, commercial SVG label design (viewBox='0 0 600 400') for: {prompt}. "
            "Output ONLY raw <svg ...>...</svg> markup with no markdown fences."
        )
        g_resp = await client.post(
            gemini_url,
            json={"contents": [{"parts": [{"text": svg_prompt}]}]},
        )
        if g_resp.status_code == 200:
            candidates = g_resp.json().get("candidates") or []
            text = ""
            if candidates:
                parts = candidates[0].get("content", {}).get("parts") or []
                text = "".join(p.get("text", "") for p in parts).strip()
            if "<svg" in text and "</svg>" in text:
                svg_start = text.index("<svg")
                svg_end = text.rindex("</svg>") + len("</svg>")
                svg_markup = text[svg_start:svg_end]
                b64_svg = base64.b64encode(svg_markup.encode("utf-8")).decode("ascii")
                return f"data:image/svg+xml;base64,{b64_svg}", "Google AI Studio (Gemini 2.0 Vector)"

        raise RuntimeError(f"Google AI Studio error ({g_resp.status_code}): {g_resp.text[:300]}")


async def send_design_to_bale(
    *,
    bot_token: str,
    chat_id: str,
    order_id: str,
    caption: str,
    image_data_url: str | None = None,
) -> dict[str, Any]:
    """Sends a design proof + Approve/Reject inline keyboard to a Bale Messenger chat."""
    base_url = f"https://tapi.bale.ai/bot{bot_token.strip()}"
    reply_markup = {
        "inline_keyboard": [
            [
                {"text": "✅ تایید نهایی طرح", "callback_data": f"approve:{order_id}"},
                {"text": "✏️ رد و ارسال تغییرات", "callback_data": f"reject:{order_id}"},
            ]
        ]
    }
    async with httpx.AsyncClient(timeout=25.0) as client:
        if image_data_url and image_data_url.startswith("data:image/png;base64,"):
            raw_b64 = image_data_url.split(",", 1)[1]
            img_bytes = base64.b64decode(raw_b64)
            import json

            resp = await client.post(
                f"{base_url}/sendPhoto",
                data={
                    "chat_id": chat_id.strip(),
                    "caption": caption[:1024],
                    "reply_markup": json.dumps(reply_markup, ensure_ascii=False),
                },
                files={"photo": ("design_concept.png", img_bytes, "image/png")},
            )
        else:
            resp = await client.post(
                f"{base_url}/sendMessage",
                json={
                    "chat_id": chat_id.strip(),
                    "text": caption,
                    "reply_markup": reply_markup,
                },
            )
        if resp.status_code != 200:
            raise RuntimeError(f"Bale API HTTP {resp.status_code}: {resp.text[:250]}")
        data = resp.json()
        if not data.get("ok"):
            raise RuntimeError(f"Bale API error: {data.get('description', 'Unknown error')}")
        return data


async def fetch_bale_updates(*, bot_token: str) -> list[dict[str, Any]]:
    base_url = f"https://tapi.bale.ai/bot{bot_token.strip()}"
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(f"{base_url}/getUpdates")
        if resp.status_code != 200:
            raise RuntimeError(f"Bale getUpdates HTTP {resp.status_code}: {resp.text[:200]}")
        data = resp.json()
        return list(data.get("result") or [])


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
