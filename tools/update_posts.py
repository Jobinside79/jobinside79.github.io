"""네이버 블로그 RSS의 새 글을 posts.json에 추가합니다.

카테고리는 이미 posts.json에 있는 글이 RSS에서 어떤 카테고리인지 보고 정합니다.
어느 탭인지 알 수 없는 카테고리의 글은 추가하지 않고 로그에만 남깁니다.
"""
import collections, datetime as dt, json, os, re, sys, urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

RSS = "https://rss.blog.naver.com/wasgd94.xml"
KST = dt.timezone(dt.timedelta(hours=9))
PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "posts.json")


def read_feed(raw):
    items = []
    for it in ET.fromstring(raw).iter("item"):
        url = (it.findtext("guid") or "") + " " + (it.findtext("link") or "")
        m = re.search(r"wasgd94/(\d+)|logNo=(\d+)", url)
        title = re.sub(r"\s+", " ", it.findtext("title") or "").strip()
        if not m or not title:
            continue
        when = parsedate_to_datetime(it.findtext("pubDate").strip()).astimezone(KST)
        items.append((int(m[1] or m[2]), title, when.strftime("%Y.%m.%d"),
                      (it.findtext("category") or "").strip()))
    return items


def merge(posts, items):
    where = {r[0]: k for k, rows in posts.items() for r in rows}
    votes = collections.defaultdict(collections.Counter)
    for no, _, _, cat in items:
        if no in where:
            votes[cat][where[no]] += 1
    tab = {c: v.most_common(1)[0][0] for c, v in votes.items()}
    # 예전에 일부러 뺀 글이 되살아나지 않도록 최근 글만 봅니다.
    newest = max(r[2] for rows in posts.values() for r in rows)
    since = (dt.datetime.strptime(newest, "%Y.%m.%d") - dt.timedelta(days=7)).strftime("%Y.%m.%d")
    added, skipped = [], []
    for no, title, date, cat in items:
        if no in where or date < since:
            continue
        if cat not in tab:
            skipped.append((cat, title))
            continue
        posts[tab[cat]].append([no, title, date])
        where[no] = tab[cat]
        added.append((tab[cat], date, title))
    for k in {a[0] for a in added}:
        posts[k].sort(key=lambda r: (r[2], r[0]), reverse=True)
    return added, skipped, tab


def main():
    req = urllib.request.Request(RSS, headers={"User-Agent": "jobinside-site-updater"})
    items = read_feed(urllib.request.urlopen(req, timeout=60).read())
    if not items:
        sys.exit("RSS에서 글을 읽지 못했습니다.")
    with open(PATH, encoding="utf-8") as f:
        posts = json.load(f)
    added, skipped, tab = merge(posts, items)
    print(f"RSS 글 {len(items)}개, 카테고리 연결: {tab}")
    if not tab:
        sys.exit("RSS와 posts.json에 겹치는 글이 없어 카테고리를 정할 수 없습니다.")
    for a in added:
        print("추가:", *a)
    for s in skipped:
        print("건너뜀(탭을 알 수 없는 카테고리):", *s)
    if added:
        with open(PATH, "w", encoding="utf-8") as f:
            json.dump(posts, f, ensure_ascii=False, separators=(",", ":"))
    else:
        print("새 글이 없습니다.")


if __name__ == "__main__":
    main()
