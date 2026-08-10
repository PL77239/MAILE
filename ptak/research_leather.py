#!/usr/bin/env python3
"""Research each extracted company for leather apparel offerings."""
from __future__ import annotations

import json
import re
import time
import hashlib
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent
IN_PATH = ROOT / "extracted_companies.json"
OUT_PATH = ROOT / "research_results.json"
CACHE_DIR = ROOT / "research_cache"
CACHE_DIR.mkdir(exist_ok=True)

UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": UA, "Accept-Language": "pl-PL,pl;q=0.9,en;q=0.8"})

# Immediate excludes: underwear / lingerie / socks / shirts-only / uniforms / BHP / oil etc.
HARD_EXCLUDE = {
    "julimex.pl": ("exclude", "Lingerie / underwear brand (Julimex)"),
    "detex.pl": ("exclude", "Underwear wholesaler (bielizna@)"),
    "milena-skarpety.pl": ("exclude", "Socks manufacturer"),
    "venauniformy.pl": ("exclude", "Uniforms, not fashion leather apparel"),
    "kegel.pl": ("exclude", "BHP / workwear"),
    "sas-oil.com.pl": ("exclude", "Oil company, not apparel"),
    "extrakoszule.com.pl": ("exclude", "Shirts specialist (koszule)"),
    "fabiankoszule.pl": ("exclude", "Shirts specialist (koszule)"),
    "tudor-koszule.pl": ("exclude", "Shirts specialist (koszule)"),
    "jurmarkoszule.pl": ("exclude", "Shirts specialist (koszule)"),
    "hurtkoszul.pl": ("exclude", "Shirts wholesaler"),
    "pepco.eu": ("exclude", "Discount general merchandise, not leather apparel focus"),
    "kik-textilien.com": ("exclude", "Discount textiles / general apparel"),
}

NAME_EXCLUDE_KEYWORDS = [
    (r"bielizna", "Underwear in name/email"),
    (r"skarpety", "Socks"),
    (r"koszul", "Shirts-focused"),
    (r"uniform", "Uniforms"),
    (r"\bbhp\b", "BHP / workwear"),
]

# Strong leather apparel signals (Polish + English)
LEATHER_POS = [
    r"kurtk[ai].{0,20}sk[oó]rz",
    r"sk[oó]rzan[aey]\s+kurtk",
    r"odzie[zż]\s+sk[oó]rz",
    r"sk[oó]rzan[aey]\s+odzie",
    r"sk[oó]rzan[aey]\s+p[lł]aszcz",
    r"sk[oó]rzan[aey]\s+kamizel",
    r"sk[oó]rzan[eę]\s+spodnie",
    r"leather\s+jacket",
    r"leather\s+coat",
    r"leather\s+apparel",
    r"leather\s+clothing",
    r"leather\s+wear",
    r"genuine\s+leather",
    r"skóra\s+naturalna",
    r"natural\s+leather",
    r"z\s+naturalnej\s+sk[oó]ry",
    r"ze\s+sk[oó]ry\s+naturalnej",
    r"100%\s+sk[oó]ra",
    r"sk[oó]ra\s+licowa",
    r"sk[oó]ra\s+bydl[eę]ca",
    r"nappa\s+leather",
    r"lambskin",
    r"sheepskin\s+coat",
    r"ko[zż]uch",
]

# Weak / ambiguous — leather accessories, shoes, bags, faux, upholstery
LEATHER_WEAK = [
    r"sk[oó]rzan[aey]\s+torebk",
    r"sk[oó]rzan[eę]\s+buty",
    r"leather\s+bag",
    r"leather\s+shoes",
    r"leather\s+boots",
    r"sk[oó]rzan[eę]\s+akcesor",
    r"eko[\-\s]?sk[oó]ra",
    r"eco[\-\s]?leather",
    r"faux\s+leather",
    r"sztuczna\s+sk[oó]ra",
    r"sk[oó]ropodob",
]

# Categories that often appear with leather apparel brands in PL market
CATEGORY_HINTS = [
    r"/kurtki-skorzane",
    r"/skorzane",
    r"/leather",
    r"kategoria.{0,40}sk[oó]rz",
    r"kategoria.{0,40}leather",
]


def cache_get(key: str) -> str | None:
    p = CACHE_DIR / f"{hashlib.sha1(key.encode()).hexdigest()}.txt"
    if p.exists():
        return p.read_text(errors="ignore")
    return None


def cache_set(key: str, value: str) -> None:
    p = CACHE_DIR / f"{hashlib.sha1(key.encode()).hexdigest()}.txt"
    p.write_text(value, errors="ignore")


def fetch(url: str, timeout: int = 12) -> tuple[int | None, str]:
    cached = cache_get(url)
    if cached is not None:
        # format: STATUS\nBODY
        if "\n" in cached:
            status_s, body = cached.split("\n", 1)
            try:
                return int(status_s), body
            except ValueError:
                return None, cached
        return None, cached
    try:
        r = SESSION.get(url, timeout=timeout, allow_redirects=True)
        body = r.text[:400_000]
        cache_set(url, f"{r.status_code}\n{body}")
        return r.status_code, body
    except Exception as e:
        cache_set(url, f"0\nERROR:{e}")
        return None, f"ERROR:{e}"


def visible_text(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "noscript", "svg"]):
        tag.decompose()
    return soup.get_text(" ", strip=True)


def score_text(text: str) -> dict:
    low = text.lower()
    pos_hits = []
    for pat in LEATHER_POS:
        if re.search(pat, low, re.I):
            pos_hits.append(pat)
    weak_hits = []
    for pat in LEATHER_WEAK:
        if re.search(pat, low, re.I):
            weak_hits.append(pat)
    cat_hits = []
    for pat in CATEGORY_HINTS:
        if re.search(pat, low, re.I):
            cat_hits.append(pat)
    # generic mentions
    skora_count = len(re.findall(r"sk[oó]r", low))
    leather_count = len(re.findall(r"\bleather\b", low))
    return {
        "pos_hits": pos_hits[:20],
        "weak_hits": weak_hits[:20],
        "cat_hits": cat_hits[:10],
        "skora_count": skora_count,
        "leather_count": leather_count,
    }


def find_candidate_links(base_url: str, html: str) -> list[str]:
    soup = BeautifulSoup(html, "lxml")
    keywords = (
        "skor",
        "skór",
        "leather",
        "kurtk",
        "jacket",
        "odziez",
        "odzież",
        "collection",
        "kolekcja",
        "produkty",
        "products",
        "shop",
        "sklep",
        "katalog",
        "category",
        "kategoria",
    )
    links = []
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        label = (a.get_text(" ", strip=True) or "") + " " + href
        low = label.lower()
        if any(k in low for k in keywords):
            full = urljoin(base_url, href)
            if urlparse(full).scheme in ("http", "https"):
                links.append(full)
    # unique preserve order
    seen = set()
    out = []
    for u in links:
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out[:12]


def ddg_search(query: str, max_results: int = 5) -> list[dict]:
    key = f"ddg:{query}"
    cached = cache_get(key)
    if cached is not None:
        try:
            return json.loads(cached)
        except Exception:
            pass
    results = []
    try:
        from duckduckgo_search import DDGS

        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=max_results):
                results.append(
                    {
                        "title": r.get("title", ""),
                        "href": r.get("href", ""),
                        "body": r.get("body", ""),
                    }
                )
    except Exception as e:
        results = [{"title": "ERROR", "href": "", "body": str(e)}]
    cache_set(key, json.dumps(results, ensure_ascii=False))
    time.sleep(0.6)
    return results


def decide(company: dict, evidence: dict) -> dict:
    domain = company.get("domain")
    name = company["name"]
    emails = company["emails"]
    blob = " ".join(emails) + " " + name

    for pat, reason in NAME_EXCLUDE_KEYWORDS:
        if re.search(pat, blob, re.I):
            return {
                **company,
                "verdict": "exclude",
                "reason": reason,
                "evidence": evidence,
            }

    if domain in HARD_EXCLUDE:
        v, reason = HARD_EXCLUDE[domain]
        return {**company, "verdict": v, "reason": reason, "evidence": evidence}

    pos = evidence.get("pos_hits", [])
    weak = evidence.get("weak_hits", [])
    cat = evidence.get("cat_hits", [])
    skora = evidence.get("skora_count", 0)
    leather = evidence.get("leather_count", 0)
    search_pos = evidence.get("search_pos", False)
    search_note = evidence.get("search_note", "")

    if pos or cat:
        return {
            **company,
            "verdict": "include",
            "reason": f"Leather apparel signals on site/search ({len(pos)} pos, {len(cat)} cat)",
            "evidence": evidence,
        }

    if search_pos:
        return {
            **company,
            "verdict": "include",
            "reason": f"Search indicates leather apparel: {search_note}",
            "evidence": evidence,
        }

    if weak and (skora >= 5 or leather >= 3):
        return {
            **company,
            "verdict": "maybe",
            "reason": "Leather mentions mostly accessories/shoes/faux — needs review",
            "evidence": evidence,
        }

    if skora >= 8 or leather >= 5:
        return {
            **company,
            "verdict": "maybe",
            "reason": "Many leather-related words but no clear apparel category match",
            "evidence": evidence,
        }

    return {
        **company,
        "verdict": "exclude",
        "reason": "No clear leather apparel offering found",
        "evidence": evidence,
    }


def research_one(company: dict) -> dict:
    domain = company.get("domain")
    name = company["name"]
    evidence = {
        "pages": [],
        "pos_hits": [],
        "weak_hits": [],
        "cat_hits": [],
        "skora_count": 0,
        "leather_count": 0,
        "search_pos": False,
        "search_note": "",
        "search_results": [],
    }

    # Hard exclude early
    blob = " ".join(company["emails"]) + " " + name
    for pat, reason in NAME_EXCLUDE_KEYWORDS:
        if re.search(pat, blob, re.I):
            return decide(company, evidence)
    if domain in HARD_EXCLUDE:
        return decide(company, evidence)

    urls = []
    if domain:
        urls.extend(
            [
                f"https://{domain}",
                f"https://www.{domain}",
                f"http://{domain}",
            ]
        )

    html = ""
    base = None
    for u in urls:
        status, body = fetch(u)
        evidence["pages"].append({"url": u, "status": status, "bytes": len(body)})
        if status and status < 400 and body and not body.startswith("ERROR:"):
            html = body
            base = u
            break

    texts = []
    if html:
        texts.append(visible_text(html))
        # follow promising links
        for link in find_candidate_links(base, html)[:6]:
            st, body = fetch(link)
            evidence["pages"].append({"url": link, "status": st, "bytes": len(body)})
            if st and st < 400 and body and not body.startswith("ERROR:"):
                texts.append(visible_text(body))

    combined = "\n".join(texts)
    scored = score_text(combined)
    evidence.update(
        {
            "pos_hits": scored["pos_hits"],
            "weak_hits": scored["weak_hits"],
            "cat_hits": scored["cat_hits"],
            "skora_count": scored["skora_count"],
            "leather_count": scored["leather_count"],
        }
    )

    # If not clearly positive, use search
    need_search = not evidence["pos_hits"] and not evidence["cat_hits"]
    # Also search for known leather brands / maybes to confirm
    if need_search or domain in {
        "ochnik.com",
        "lafei-nier.pl",
        "greywolf.pl",
        "matterhorn.pl",
        "outlaw.com.pl",
        "volcano.pl",
        "giacomo.pl",
        "digel.pl",
        "magdabutrym.com",
        "peters.pl",
        "feniks.pl",
        "max-el.pl",
        "kastor.pl",
        "richwell.pl",
        "modextil.com",
        "italiamoda.pl",
    }:
        q_name = name if not domain else f"{name} {domain}"
        queries = [
            f'{q_name} kurtka skórzana',
            f'{q_name} "odzież skórzana" OR "skórzana kurtka" OR "leather jacket"',
        ]
        all_search_text = []
        search_results = []
        for q in queries[:2]:
            res = ddg_search(q, max_results=5)
            search_results.extend(res)
            for r in res:
                all_search_text.append(
                    f"{r.get('title','')} {r.get('body','')} {r.get('href','')}"
                )
        evidence["search_results"] = search_results[:10]
        search_blob = "\n".join(all_search_text)
        s_scored = score_text(search_blob)
        # Only count search as positive if hits relate to apparel leather AND mention company-ish
        if s_scored["pos_hits"] or s_scored["cat_hits"]:
            # verify company name or domain appears near results
            company_tokens = [t for t in re.split(r"\W+", name.lower()) if len(t) > 3]
            if domain:
                company_tokens.append(domain.split(".")[0].lower())
            joined = search_blob.lower()
            if any(tok in joined for tok in company_tokens):
                evidence["search_pos"] = True
                evidence["search_note"] = ", ".join(
                    (s_scored["pos_hits"] + s_scored["cat_hits"])[:5]
                )
                # merge counts
                evidence["pos_hits"] = list(
                    dict.fromkeys(evidence["pos_hits"] + s_scored["pos_hits"])
                )[:20]

    return decide(company, evidence)


def main():
    data = json.loads(IN_PATH.read_text())
    companies = data["companies"]
    results = []
    # Also research unmapped free emails as individual unknown contacts (usually exclude unless searchable)
    for e in data.get("free_unmapped", []):
        local = e.split("@")[0]
        companies.append(
            {
                "domain": None,
                "name": local.replace(".", " ").replace("_", " ").title(),
                "emails": [e],
                "website": None,
                "source": "free_unmapped",
            }
        )

    print(f"Researching {len(companies)} entries...")
    # sequential-ish with small pool to avoid bans
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(research_one, c): c for c in companies}
        done = 0
        for fut in as_completed(futs):
            done += 1
            try:
                res = fut.result()
            except Exception as e:
                c = futs[fut]
                res = {
                    **c,
                    "verdict": "maybe",
                    "reason": f"Research error: {e}",
                    "evidence": {},
                }
            results.append(res)
            if done % 10 == 0 or done == len(companies):
                inc = sum(1 for r in results if r["verdict"] == "include")
                exc = sum(1 for r in results if r["verdict"] == "exclude")
                may = sum(1 for r in results if r["verdict"] == "maybe")
                print(f"[{done}/{len(companies)}] include={inc} exclude={exc} maybe={may}")

    # stable sort
    results.sort(key=lambda r: (r["verdict"], r["name"].lower()))
    OUT_PATH.write_text(json.dumps(results, indent=2, ensure_ascii=False))
    print(f"Wrote {OUT_PATH}")
    print("\n=== INCLUDE ===")
    for r in results:
        if r["verdict"] == "include":
            print(f"+ {r['name']}: {', '.join(r['emails'])} | {r['reason']}")
    print("\n=== MAYBE ===")
    for r in results:
        if r["verdict"] == "maybe":
            print(f"? {r['name']}: {', '.join(r['emails'])} | {r['reason']}")


if __name__ == "__main__":
    main()
