import sys, time, json, collections
sys.path.insert(0, ".")
from finshorts import visuals as v
API = "https://commons.wikimedia.org/w/api.php"
def body(r):
    d = r.json(); pg = d.get("query", {}).get("pages")
    if pg: return f"{len(pg)} pages, {sum('imageinfo' in p for p in pg.values())} with imageinfo; continue={list(d.get('continue', {}))}"
    return "NO PAGES " + json.dumps(d)[:500] + " | " + str({k: h for k, h in r.headers.items() if k.lower() in ("retry-after", "mediawiki-api-error", "x-cache", "age", "server")})
for gap in (0, 1.5):
    print("== gap", gap)
    for n in ["Vladimir Putin", "Marco Rubio", "Sheikh Hasina"]:
        for k in range(4):
            r = v._get(API, params={"action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
                "gsrsearch": f"filetype:bitmap  {n}", "gsrlimit": 12, "prop": "imageinfo", "iiprop": "url|size|extmetadata", "iiurlwidth": 1400})
            print(n, k, body(r)); time.sleep(gap)
print("== other endpoints")
for n in ["Vladimir Putin", "Sheikh Hasina"]:
    r = v._get("https://en.wikipedia.org/w/api.php", params={"action": "query", "titles": n, "redirects": 1, "prop": "pageimages", "piprop": "name", "pilicense": "free", "format": "json"})
    print(n, r.text[:300])
r = v._get(API, params={"action": "query", "format": "json", "titles": "File:Finnish President Alexander Stubb arrives to the South Portico of the White House for a meeting with President Donald Trump (cropped 2).jpg", "prop": "imageinfo", "iiprop": "url"})
print(r.text[:500])
