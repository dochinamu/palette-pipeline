"""Scout (X): find recent Korean posts that promoted an app or small product well, to learn their formats.

    python -m pipeline.x_scout --week 2026-12-05 --dry-run   # what it would read and the most it may cost
    python -m pipeline.x_scout --week 2026-12-05             # -> runs/x-week-20261205/x_refs.json

Owner decision (2026-12-05 18:17): search automatically; she corrects or adds later in docs/references/x/manual.md
(links with notes; read here too, marked "owner", ranked first). Settings: config/x.yaml scout.
Search stays off (scout.search: false) until the use case description in the X developer console covers searching
other people's posts; until then only the owner's manual.md links are read.
Score = (likes + 2 x reposts + replies + quotes) / (followers + 100): reach for the account's size, so a small
account whose post spread counts more than a big account's ordinary post. One account gives at most per_author posts.
x_refs.json holds other people's text only for the pattern step and the originality check, is never committed
(.gitignore runs/**/x_refs.json), and loses its text fields after keep_text_days (metrics stay).
Nothing here likes, replies, reposts or follows anyone.
"""
import argparse
import re
import sys
from datetime import date, datetime

from pipeline.config import ROOT, load_settings
from pipeline.experiment import KST, now_iso, read_json, write_json

STATUS_RE = re.compile(r"(?:x|twitter)\.com/[^/\s]+/status/(\d+)")
MANUAL = ROOT / "docs" / "references" / "x" / "manual.md"


def x_week_dir(start: date):
    return ROOT / "runs" / f"x-week-{start:%Y%m%d}"


def engagement(m: dict) -> int:
    return sum(int(m.get(k) or 0) for k in ("like_count", "retweet_count", "reply_count", "quote_count"))


def score(p: dict) -> float:
    m = p.get("metrics") or {}
    hits = (int(m.get("like_count") or 0) + 2 * int(m.get("retweet_count") or 0)
            + int(m.get("reply_count") or 0) + int(m.get("quote_count") or 0))
    return round(hits / ((p.get("followers") or 0) + 100), 4)


def select(posts: list[dict], top_n: int, per_author: int, min_engagement: int) -> list[dict]:
    """Owner's picks first, then by score; drop weak found posts; at most per_author per account."""
    seen, pool = set(), []
    for p in posts:
        if p["id"] in seen:
            continue
        seen.add(p["id"])
        if p.get("owner") or engagement(p.get("metrics") or {}) >= min_engagement:
            pool.append({**p, "score": score(p)})
    pool.sort(key=lambda p: (not p.get("owner"), -p["score"]))
    per, out = {}, []
    for p in pool:
        a = p.get("author_id") or p.get("username")
        if per.get(a, 0) >= per_author:
            continue
        per[a] = per.get(a, 0) + 1
        out.append(p)
        if len(out) >= top_n:
            break
    return out


def manual_refs(path=MANUAL) -> list[tuple[str, str]]:
    """[(post id, owner's note)] from manual.md lines that hold an X status link (the example line is skipped)."""
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.lstrip().startswith("예:"):
            continue
        m = STATUS_RE.search(line)
        if m:
            out.append((m.group(1), line[m.end():].strip(" -:\t")))
    return out


def prune_old_text(keep_days: int, today: date) -> list[str]:
    """Drop "text" from x_refs.json files older than keep_days (metrics and ids stay). Returns the files changed."""
    changed = []
    for f in sorted((ROOT / "runs").glob("x-week-*/x_refs.json")):
        d = read_json(f)
        made = (d.get("made_at") or "")[:10]
        if d.get("text_removed_at") or not made or (today - date.fromisoformat(made)).days < keep_days:
            continue
        for p in d.get("posts", []) + d.get("all", []):
            p.pop("text", None)
        d["text_removed_at"] = now_iso()
        write_json(f, d)
        changed.append(str(f.relative_to(ROOT)))
    return changed


def run(week, x, cfg: dict, manual_path=MANUAL) -> dict:
    """Owner's links first, then (if search is on) each query until max_posts would be passed. Writes x_refs.json."""
    budget, got, read = cfg["max_posts"], [], 0
    manual = manual_refs(manual_path)
    notes = dict(manual)
    if manual:
        ids = [i for i, _ in manual][:budget]
        for p in x.lookup(ids):
            got.append({**p, "owner": True, "owner_note": notes.get(p["id"], "")})
        read += len(ids)
    if cfg.get("search"):
        for q in cfg["queries"]:
            n = min(cfg["per_query"], budget - read)
            if n < 10:   # the API returns at least 10 per request
                break
            posts, _ = x.search_recent(q, max_results=n)
            read += len(posts)
            got += [{**p, "query": q} for p in posts]
    top = select(got, cfg["top_n"], cfg["per_author"], cfg["min_engagement"])
    data = {"made_at": now_iso(), "search": bool(cfg.get("search")), "queries": cfg["queries"] if cfg.get("search") else [],
            "posts_read": read, "est_cost_usd": round(read * 0.005, 3), "posts": top,
            "all": [{k: v for k, v in p.items() if k != "text"} for p in got]}
    week.mkdir(parents=True, exist_ok=True)
    write_json(week / "x_refs.json", data)
    return data


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--week", required=True, help="first posting day of the X week, YYYY-MM-DD")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--product", default="palette", help="palette (default) or a config/products/<name>.yaml")
    a = ap.parse_args()
    from pipeline import product as prod
    product = prod.load(a.product)
    cfg = dict(load_settings("x")["scout"])
    manual = MANUAL
    if product:
        cfg["queries"] = product["scout"]["queries"]
        manual = ROOT / product.get("manual_refs", "docs/references/x/manual.md")
    start = date.fromisoformat(a.week)
    week = prod.week_dir(product, start)
    n_manual = len(manual_refs(manual))
    if a.dry_run:
        print(f"사람이 고른 링크: {n_manual}개 ({manual.relative_to(ROOT)})")
        if cfg.get("search"):
            print("자동 검색: 켜짐")
            for q in cfg["queries"]:
                print(f"  {q}  (최대 {cfg['per_query']}개)")
        else:
            print("자동 검색: 꺼짐 (config/x.yaml scout.search). 콘솔 사용 사례 설명에 검색이 들어간 뒤 켜기")
        print(f"이번 실행 상한: 글 {cfg['max_posts']}개, 약 ${cfg['max_posts'] * 0.005:.2f}")
        print(f"결과 파일: {week.relative_to(ROOT)}/x_refs.json")
        return
    if not cfg.get("search") and not n_manual:
        sys.exit("자동 검색이 꺼져 있고 manual.md에 링크도 없어요. 참고할 X 글 링크를 manual.md에 넣어 주세요.")
    from tools.x_api import X
    for f in prune_old_text(cfg["keep_text_days"], datetime.now(KST).date()):
        print(f"  {f}: {cfg['keep_text_days']}일 지난 원문 지움(숫자는 남김)")
    reader = (product or {}).get("scout_account_prefix") or prod.prefix(product)   # reading needs any of our accounts
    data = run(week, X(prefix=reader), cfg, manual_path=manual)
    print(f"읽은 글 {data['posts_read']}개 (약 ${data['est_cost_usd']}), 고른 글 {len(data['posts'])}개")
    for p in data["posts"][:10]:
        m = p["metrics"]
        print(f"  {p['score']:>7}  @{p.get('username')} 팔로워 {p.get('followers')}  좋아요 {m.get('like_count')} "
              f"리포스트 {m.get('retweet_count')}  https://x.com/{p.get('username')}/status/{p['id']}")
    if not data["posts"]:
        sys.exit("고른 글이 없어요. 검색어나 min_engagement를 바꾸거나 manual.md에 글을 더하세요.")


if __name__ == "__main__":
    main()
