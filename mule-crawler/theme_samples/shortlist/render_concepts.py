"""Regenerate the review HTML using the V2 production renderer."""
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent
CRAWLER = OUT.parent.parent
sys.path.insert(0, str(CRAWLER.parent / "mule-crawler-v2"))

from eroom_themes import MOCK
from promo_templates import THEMES, render


def write_previews():
    for theme in THEMES:
        for branch, rooms in [("samsung", MOCK), ("bongcheon", [])]:
            (OUT / f"{theme}-{branch}.html").write_text(
                render(theme, branch, "2026-12-04", rooms, img_root=CRAWLER / "img"), encoding="utf-8"
            )
    cards = "".join(
        f'<article><a href="{theme}-samsung.html"><img src="{theme}.png" alt="{name} 시안"></a>'
        f'<div><h2>{theme[:2]} {name}</h2><p><a href="{theme}-samsung.html">삼성점 · 공실</a> '
        f'<a href="{theme}-bongcheon.html">봉천점 · 만실</a></p></div></article>'
        for theme, name in THEMES.items()
    )
    (OUT / "index.html").write_text(f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>이룸 스튜디오 뮬 홍보 시안</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#f8f6f2;color:#242428;font:16px/1.6 'Noto Sans KR','Malgun Gothic',sans-serif}}
main{{max-width:1500px;margin:auto;padding:32px clamp(16px,4vw,56px)}}h1{{margin:0;letter-spacing:-.065em;font-size:clamp(27px,4vw,52px)}}
header p{{margin:4px 0 22px;color:#4b4a50}}.gallery{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(190px,100%),1fr));gap:14px}}
article{{background:#fff;border:1px solid #bdb7b0}}article img{{width:100%;height:auto;display:block;aspect-ratio:760/1150;object-fit:cover;object-position:top}}
article div{{padding:12px}}h2{{font-size:17px;margin:0 0 6px}}article p{{margin:0;display:flex;gap:6px 12px;flex-wrap:wrap;font-size:13px}}
a{{color:#233d83;text-underline-offset:3px}}a:focus-visible{{outline:3px solid #233d83;outline-offset:3px}}
</style></head><body><main><header><h1>뮬 홍보 시안 5종</h1>
<p>같은 공실 예시로 디자인을 비교해 보세요. 봉천점은 만실 상태 예시입니다.</p></header>
<div class="gallery">{cards}</div></main></body></html>
""", encoding="utf-8")


if __name__ == "__main__":
    write_previews()
