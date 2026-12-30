import sys, re, time, json, pathlib
sys.path.insert(0, ".")
from finshorts import visuals as v
API = "https://commons.wikimedia.org/w/api.php"
def lic(ii): return re.sub(r"<[^>]+>", "", ii["extmetadata"].get("LicenseShortName", {}).get("value", "")).strip()
for n in ["Vladimir Putin", "Xi Jinping", "Volodymyr Zelenskyy", "Marco Rubio", "Sheikh Hasina", "Mark Zuckerberg", "Kevin Warsh"]:
    r = v._get(API, params={"action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
        "gsrsearch": f"filetype:bitmap  {n}", "gsrlimit": 12, "prop": "imageinfo", "iiprop": "url|size|extmetadata", "iiurlwidth": 1400})
    print("==", n, r.status_code, "kept:", len(v._wikimedia(n, 3)), "usgov:", len(v._usgov(n, 3)))
    for p in r.json().get("query", {}).get("pages", {}).values():
        ii = p["imageinfo"][0]; t = p["title"].lower(); why = []
        if n.lower() not in re.sub(r"[_\-]", " ", t): why.append("name")
        why += ["word:" + b for b in ("map", "flag", "locator", "diagram", "chart", "coat of arms", "svg", "wall", "brick", "ruin", "arch") if b in t]
        if not lic(ii).lower().startswith(v.OK_LICENSES): why.append("licence:" + lic(ii))
        if min(ii["width"], ii["height"]) < 700: why.append("small")
        if ii["extmetadata"].get("Restrictions", {}).get("value"): why.append("restr:" + ii["extmetadata"]["Restrictions"]["value"])
        print("   ", p["title"][5:95], "|", why)
    time.sleep(1)
