"""Fetch and validate curated Indian cinema celebrity portraits from Wikipedia/Wikimedia Commons."""

from __future__ import annotations

import io
import json
import os
import sys
from pathlib import Path
from typing import Any

import requests
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATASET_DIR = PROJECT_ROOT / "celebrity_dataset"
MANIFEST_PATH = DATASET_DIR / "celebrities.json"

HEADERS = {
    "User-Agent": "AICelebrityFaceMatcher/1.0 (https://github.com/local-dev/ai-celebrity-matcher; educational project)"
}

CELEBRITIES: list[dict[str, Any]] = [
    # HEROES
    {"id": "hero_vijay", "full_name": "Vijay", "wiki_title": "Vijay_(actor)", "cinema_industry": "Tamil", "category_eligibility": ["hero"]},
    {"id": "hero_rajinikanth", "full_name": "Rajinikanth", "wiki_title": "Rajinikanth", "cinema_industry": "Tamil", "category_eligibility": ["hero"]},
    {"id": "hero_prabhas", "full_name": "Prabhas", "wiki_title": "Prabhas", "cinema_industry": "Telugu", "category_eligibility": ["hero"]},
    {"id": "hero_allu_arjun", "full_name": "Allu Arjun", "wiki_title": "Allu_Arjun", "cinema_industry": "Telugu", "category_eligibility": ["hero"]},
    {"id": "hero_mohanlal", "full_name": "Mohanlal", "wiki_title": "Mohanlal", "cinema_industry": "Malayalam", "category_eligibility": ["hero"]},
    {"id": "hero_yash", "full_name": "Yash", "wiki_title": "Yash_(actor)", "cinema_industry": "Kannada", "category_eligibility": ["hero"]},
    {"id": "hero_shah_rukh_khan", "full_name": "Shah Rukh Khan", "wiki_title": "Shah_Rukh_Khan", "cinema_industry": "Hindi", "category_eligibility": ["hero"]},
    {"id": "hero_hrithik_roshan", "full_name": "Hrithik Roshan", "wiki_title": "Hrithik_Roshan", "cinema_industry": "Hindi", "category_eligibility": ["hero"]},

    # HEROINES
    {"id": "heroine_nayanthara", "full_name": "Nayanthara", "wiki_title": "Nayanthara", "cinema_industry": "Tamil", "category_eligibility": ["heroine"]},
    {"id": "heroine_samantha", "full_name": "Samantha Ruth Prabhu", "wiki_title": "Samantha_Ruth_Prabhu", "cinema_industry": "Telugu", "category_eligibility": ["heroine"]},
    {"id": "heroine_anushka_shetty", "full_name": "Anushka Shetty", "wiki_title": "Anushka_Shetty", "cinema_industry": "Telugu", "category_eligibility": ["heroine"]},
    {"id": "heroine_sai_pallavi", "full_name": "Sai Pallavi", "wiki_title": "Sai_Pallavi", "cinema_industry": "Malayalam", "category_eligibility": ["heroine"]},
    {"id": "heroine_rashmika_mandanna", "full_name": "Rashmika Mandanna", "wiki_title": "Rashmika_Mandanna", "cinema_industry": "Kannada", "category_eligibility": ["heroine"]},
    {"id": "heroine_deepika_padukone", "full_name": "Deepika Padukone", "wiki_title": "Deepika_Padukone", "cinema_industry": "Hindi", "category_eligibility": ["heroine"]},
    {"id": "heroine_alia_bhatt", "full_name": "Alia Bhatt", "wiki_title": "Alia_Bhatt", "cinema_industry": "Hindi", "category_eligibility": ["heroine"]},

    # VILLAINS
    {"id": "villain_vijay_sethupathi", "full_name": "Vijay Sethupathi", "wiki_title": "Vijay_Sethupathi", "cinema_industry": "Tamil", "category_eligibility": ["villain"]},
    {"id": "villain_fahadh_faasil", "full_name": "Fahadh Faasil", "wiki_title": "Fahadh_Faasil", "cinema_industry": "Malayalam", "category_eligibility": ["villain"]},
    {"id": "villain_prakash_raj", "full_name": "Prakash Raj", "wiki_title": "Prakash_Raj", "cinema_industry": "Tamil", "category_eligibility": ["villain"]},
    {"id": "villain_rana_daggubati", "full_name": "Rana Daggubati", "wiki_title": "Rana_Daggubati", "cinema_industry": "Telugu", "category_eligibility": ["villain"]},
    {"id": "villain_sanjay_dutt", "full_name": "Sanjay Dutt", "wiki_title": "Sanjay_Dutt", "cinema_industry": "Hindi", "category_eligibility": ["villain"]},
    {"id": "villain_nawazuddin_siddiqui", "full_name": "Nawazuddin Siddiqui", "wiki_title": "Nawazuddin_Siddiqui", "cinema_industry": ["Hindi"][0], "category_eligibility": ["villain"]},
    {"id": "villain_kichcha_sudeep", "full_name": "Kichcha Sudeep", "wiki_title": "Sudeep", "cinema_industry": "Kannada", "category_eligibility": ["villain"]},
]


def fetch_wikipedia_image_info(wiki_title: str) -> tuple[str | None, str, str]:
    """Return (image_url, license_name, page_url) for a Wikipedia article."""
    api_url = "https://en.wikipedia.org/w/api.php"
    params = {
        "action": "query",
        "titles": wiki_title,
        "prop": "pageimages|info",
        "inprop": "url",
        "pithumbsize": 640,
        "format": "json",
    }
    resp = requests.get(api_url, params=params, headers=HEADERS, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    pages = data.get("query", {}).get("pages", {})
    for page in pages.values():
        thumb = page.get("thumbnail", {}).get("source")
        page_url = page.get("fullurl", f"https://en.wikipedia.org/wiki/{wiki_title}")
        page_image = page.get("pageimage")
        license_name = "Wikimedia Commons"
        if page_image:
            meta_params = {
                "action": "query",
                "titles": f"File:{page_image}",
                "prop": "imageinfo",
                "iiprop": "extmetadata",
                "format": "json",
            }
            meta_resp = requests.get(api_url, params=meta_params, headers=HEADERS, timeout=15)
            if meta_resp.ok:
                meta_pages = meta_resp.json().get("query", {}).get("pages", {})
                for mp in meta_pages.values():
                    info_list = mp.get("imageinfo", [])
                    if info_list:
                        ext = info_list[0].get("extmetadata", {})
                        license_name = ext.get("LicenseShortName", {}).get("value", license_name)
        return thumb, license_name, page_url
    return None, "Unknown", f"https://en.wikipedia.org/wiki/{wiki_title}"


def download_and_save_image(url: str, dest_path: Path) -> None:
    """Download an image URL and save it as a clean RGB JPEG."""
    resp = requests.get(url, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    img = Image.open(io.BytesIO(resp.content)).convert("RGB")
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest_path, format="JPEG", quality=92)


def main() -> int:
    for cat in ("hero", "heroine", "villain"):
        (DATASET_DIR / cat).mkdir(parents=True, exist_ok=True)

    records: list[dict[str, Any]] = []
    for entry in CELEBRITIES:
        primary_cat = entry["category_eligibility"][0]
        rel_path = f"{primary_cat}/{entry['id']}.jpg"
        dest_path = DATASET_DIR / rel_path

        try:
            img_url, license_name, source_url = fetch_wikipedia_image_info(entry["wiki_title"])
            if not img_url:
                print(f"[SKIP] No Wikipedia image found for {entry['full_name']}")
                continue

            if not dest_path.exists():
                download_and_save_image(img_url, dest_path)
                print(f"[OK] Downloaded {entry['full_name']} -> {rel_path} ({license_name})")
            else:
                print(f"[CACHED] {entry['full_name']} -> {rel_path}")

            records.append(
                {
                    "id": entry["id"],
                    "full_name": entry["full_name"],
                    "image_path": rel_path,
                    "cinema_industry": entry["cinema_industry"],
                    "category_eligibility": entry["category_eligibility"],
                    "license": license_name,
                    "source_url": source_url,
                }
            )
        except Exception as exc:
            print(f"[ERR] Failed for {entry['full_name']}: {exc}")

    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump({"celebrities": records}, f, indent=2, ensure_ascii=False)

    print(f"\nSaved {len(records)} celebrity records to {MANIFEST_PATH}")
    return 0 if records else 1


if __name__ == "__main__":
    sys.exit(main())
