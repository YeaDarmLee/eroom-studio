"""이룸 스튜디오 뮬 홍보 이미지 테마 8종 (V1/V2 공용). 색만 다른 게 아니라 구조(섹션 순서·배치)가 전부 다르다.

render(theme, branch, today, rooms, next_date=None, img_root=None) -> 완성된 HTML 문자열
  theme  : lookbook(사진 중심 룩북) / bento(벤토 그리드) / statement(큰 문장) / gutter(좌측 라벨 에디토리얼) / chat(상담 대화)
         / route(찾아오는 길 타임라인) / blocks(컬러 블록) / vertical(세로쓰기)
  branch : samsung, hongdae ... (branch_content.BRANCHES 의 키)
  rooms  : API available_rooms (floor, name, area, price, description). 비어 있으면 만실 안내로 대체.
폰트(이 PC 설치분): Paperlogy, KoPub, Noto Sans KR, Bahnschrift, Segoe UI Variable. 없으면 맑은 고딕으로 대체.
"""
import re
from html import escape as esc
from pathlib import Path

import branch_content as BC

SANS = "'Noto Sans KR','맑은 고딕',sans-serif"
PAPER = "'Paperlogy','Noto Sans KR','맑은 고딕',sans-serif"
KOPUB = "'KoPub돋움체 Medium','Noto Sans KR','맑은 고딕',sans-serif"
KOPUBB = "'KoPub돋움체 Bold','Noto Sans KR','맑은 고딕',sans-serif"
NUM = "'Bahnschrift','Noto Sans KR','맑은 고딕',sans-serif"
UI = "'Segoe UI Variable Text','Noto Sans KR','맑은 고딕',sans-serif"
LINE_COLOR = {"1호선": "#0052A4", "2호선": "#00A84D", "5호선": "#996CAC", "9호선": "#BDB092", "인천2호선": "#ED8B00"}


# ───────────────────────── 공통 헬퍼 ─────────────────────────
def T(s, **kw):
    for k in sorted(kw, key=len, reverse=True):
        s = s.replace("$" + k, str(kw[k]))
    return s


def _area(r):
    v = r.get("area", r.get("area_pyung", 0.0))
    if isinstance(v, (int, float)):
        return f"{v:.2f}".rstrip("0").rstrip(".")
    return str(v)


def _price(r):
    p = r["price"]
    return (f"{p:,}", "원") if p < 50000 else (f"{p // 10000}", "만 원")


def _desc(r):
    return esc((r.get("description") or "쾌적한 개인 연습 공간").replace("\n", " · ").strip())


def _floor(r):
    return esc(str(r["floor"]))


def _name(r):
    return esc(str(r["name"]))


def _benefit(value):
    """'매월 -5만 원 + 1달 무료' -> ('매월 -5만 원', '1달 무료')"""
    main, _, extra = value.partition("+")
    return main.strip(), extra.strip()


def _deposit(ctx, o="<b>", c="</b>"):
    a, amt, z = ctx["b"]["deposit"]
    return f"{esc(a)}{o}{esc(amt)}{c}{esc(z)}"


def _map_note(ctx, cls):
    n = ctx["b"].get("map_note")
    return f'<p class="{cls}">{esc(n)}</p>' if n else ""


def _uri(ctx, fn):
    return (ctx["img_root"] / ctx["key"] / fn).as_uri()


def _hero(ctx):
    """대표 사진: 가로형(1.2~1.9)이고 폭 900px 이상인 첫 사진, 없으면 첫 사진"""
    imgs = ctx["b"]["images"]
    for i in imgs:
        if i[1] >= 900 and 1.2 <= i[1] / i[2] <= 1.9:
            return i
    return imgs[0]


def _rest(ctx, hero):
    return [i for i in ctx["b"]["images"] if i is not hero]


def _gallery(ctx, imgs, cls="gal"):
    """사진을 비율대로 줄 단위로 묶어 높이를 맞춘 갤러리. 비율 합이 1.6 이상이면 줄 마감, 최대 3장."""
    rows, cur, tot = [], [], 0.0
    for fn, w, h in imgs:
        ar = w / h
        cur.append((fn, ar))
        tot += ar
        if tot >= 1.6 or len(cur) == 3:
            rows.append(cur)
            cur, tot = [], 0.0
    if cur:
        rows.append(cur)
    def _row(row):
        tot = sum(ar for _, ar in row)
        solo = len(row) == 1 and tot < 1.2  # 세로 사진 한 장: 전폭으로 늘리되 높이는 제한
        return (f'<div class="gr{" solo" if solo else ""}">' + "".join(
            f'<div style="flex:{ar / tot:.3f} 1 0"><img src="{_uri(ctx, fn)}" alt=""></div>' for fn, ar in row) + '</div>')
    out = "".join(_row(r) for r in rows)
    return f'<div class="{cls}">{out}</div>'


GAL = ".gal{display:flex;flex-direction:column;gap:var(--gap,6px)}.gr{display:flex;gap:var(--gap,6px)}.gr>div{min-width:0;display:flex}.gr img{width:100%;height:100%;object-fit:cover;display:block}.gr.solo{height:520px}"


def _occ(ctx):
    """(제목, 날짜 문장, 안내)"""
    d = ctx["next_date"] or "미정 (대기 문의)"
    return ("현재 모든 룸이 만실입니다", f"가장 빠른 입실 가능 예정일은 {d} 입니다",
            "사전 예약 및 퇴실 예정 대기 신청을 해두시면 공실 발생 즉시 우선 연락을 드립니다.")


def _nearest(ctx):
    return min(ctx["b"]["stations"], key=lambda s: s[2])


def _page(css, body, bg):
    return ('<!DOCTYPE html><html lang="ko"><head><meta charset="UTF-8"><title>이룸 스튜디오 빈방</title><style>'
            '*{box-sizing:border-box}body{margin:0;padding:20px;background:' + bg + '}p,h1,h2,h3,ol,ul,figure{margin:0}'
            + GAL + css + '</style></head><body>' + body + '</body></html>')


# ═════════════════════ 1. lookbook · 사진 중심 룩북 ═════════════════════
# 꽉 찬 대표 사진 위에 이름 → 소개 → 가격표 → 사진 매거진 → 어두운 혜택 띠 → 하단 연락처
def lookbook(ctx):
    b, rooms = ctx["b"], ctx["rooms"]
    hero = _hero(ctx)
    rest = _rest(ctx, hero)
    sts = "".join(f"<li>{esc(n)}역 · {esc(l)} · 도보 {m}분</li>" for l, n, m in b["stations"])
    if rooms:
        rows = "".join(
            f'<div class="rw"><div class="nm"><small>{_floor(r)}</small>{_name(r)}</div>'
            f'<div class="in"><b>{_area(r)}㎡</b><p>{_desc(r)}</p></div><div class="pr">{_price(r)[0]}<small>{_price(r)[1]}</small></div></div>'
            for r in rooms)
    else:
        t, d, n = _occ(ctx)
        rows = f'<div class="oc"><b>{esc(t)}</b><p>{esc(d)}</p><small>{esc(n)}</small></div>'
    figs = "".join(f'<figure><img src="{_uri(ctx, fn)}" alt=""></figure>' for fn, w, h in rest)
    mas = f'<div class="sec"><div class="hd2"><b>공간</b></div><div class="mas">{figs}</div></div>' if rest else ""
    lst = lambda L: "".join(f'<li><b>{esc(t)}</b><p>{esc(d)}</p></li>' for t, d in L)
    ben = ""
    for lab, val in b["benefits"]:
        main, extra = _benefit(val)
        ben += (f'<div class="bv"><span>{esc(lab)}</span><em>{esc(main.replace("매월 ", "매월 "))}</em>'
                + (f'<u>{esc(extra)}</u>' if extra else "") + '</div>')
    css = T("""
body{font-family:$sans;color:#15171A}
.w{max-width:720px;margin:0 auto;background:#fff}
.hero{position:relative;height:680px;background:#222;overflow:hidden}.hero img{width:100%;height:100%;object-fit:cover;display:block}
.hero:after{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.05) 35%,rgba(0,0,0,.72))}
.hh{position:absolute;left:44px;right:44px;bottom:46px;z-index:1;color:#fff;display:flex;justify-content:space-between;align-items:flex-end}
.hh .br{font-size:20px;font-weight:300;letter-spacing:.01em;margin-bottom:12px}.hh h1{font-weight:100;font-size:112px;line-height:.95;letter-spacing:-.06em;margin-left:-5px}
.hh ul{list-style:none;padding:0;text-align:right;font-size:14.5px;font-weight:300;line-height:1.9;opacity:.95}
.intro{padding:72px 44px 76px;font-size:24px;font-weight:300;line-height:1.75;letter-spacing:-.03em;word-break:keep-all}
.sec{padding:0 44px 80px}
.hd2{display:flex;justify-content:space-between;align-items:baseline;padding-bottom:14px;border-bottom:1.5px solid #15171A}.hd2 b{font-size:17px;font-weight:500}.hd2 span{font-size:13px;color:#7A7F86}
.rw{display:grid;grid-template-columns:128px 1fr auto;gap:22px;align-items:center;padding:30px 0;border-bottom:1px solid #DDE0DC}
.nm{font-size:40px;font-weight:200;letter-spacing:-.04em;line-height:1.1}.nm small{display:block;font-size:13px;font-weight:400;color:#7A7F86;letter-spacing:0;margin-bottom:4px}
.in b{font-size:16px;font-weight:500}.in p{font-size:14px;color:#6B7076;margin-top:3px;word-break:keep-all}
.pr{font-family:$num;font-size:38px;font-weight:300;color:#3F6A52;letter-spacing:-.02em}.pr small{font-family:$sans;font-size:14px;margin-left:4px;color:#15171A}
.oc{padding:50px 0;text-align:center}.oc b{font-size:24px;font-weight:300}.oc p{margin:12px 0 8px;font-size:16px}.oc small{font-size:13px;color:#7A7F86}
.mas{columns:2;column-gap:12px;margin-top:24px}.mas figure{break-inside:avoid;margin-bottom:12px}.mas img{width:100%;display:block}
.two{display:grid;grid-template-columns:1fr 1fr;gap:0 40px;margin-top:20px}
.two h3{font-size:17px;font-weight:500;padding-bottom:12px;border-bottom:1.5px solid #15171A}
.two ul{list-style:none;padding:0}.two li{padding:15px 0;border-bottom:1px solid #DDE0DC}
.two b{font-size:15px;font-weight:500}.two p{font-size:13.5px;line-height:1.6;color:#6B7076;margin-top:3px;word-break:keep-all}
.map{margin-top:18px;font-size:14px;color:#6B7076;line-height:1.6}
.band{background:#15171A;color:#fff;padding:76px 44px 70px}
.band h2{font-size:26px;font-weight:300;letter-spacing:-.03em}.band .d{font-size:14px;color:#9AA0A8;margin:10px 0 34px;font-weight:300}
.bv{display:flex;align-items:baseline;gap:16px;padding:22px 0;border-top:1px solid rgba(255,255,255,.22)}.bv:last-child{border-bottom:1px solid rgba(255,255,255,.22)}
.bv span{font-size:16px;font-weight:300;flex:1}.bv em{font-style:normal;font-size:42px;font-weight:100;letter-spacing:-.04em}
.bv u{text-decoration:none;font-size:13px;background:#A8C8B4;color:#15171A;border-radius:99px;padding:3px 12px;font-weight:500}
.ft{background:#F1F2EF;padding:60px 44px 56px}.ft .dp{font-size:15px;color:#4A4F55}.ft .dp b{font-weight:700}
.ct{display:flex;gap:56px;margin-top:30px}.ct small{display:block;font-size:13px;color:#7A7F86}.ct b{font-size:44px;font-weight:200;letter-spacing:-.03em}
.ft .nt{font-size:13.5px;color:#6B7076;margin-top:22px}
""", sans=SANS, num=NUM)
    body = f"""<div class="w"><div class="hero"><img src="{_uri(ctx, hero[0])}" alt=""><div class="hh"><div><div class="br">이룸 스튜디오</div><h1>{esc(b['name'])}</h1></div><ul>{sts}</ul></div></div>
<p class="intro">{'<br>'.join(esc(x) for x in b['intro'])}</p>
<div class="sec"><div class="hd2"><b>지금 입실 가능한 룸</b><span>{esc(ctx['today'])} 기준</span></div>{rows}</div>
{mas}
<div class="sec"><div class="two"><div><h3>룸 사양</h3><ul>{lst(b['specs'])}</ul></div><div><h3>공용 시설</h3><ul>{lst(b['facilities'])}</ul></div></div>{_map_note(ctx, 'map')}</div>
<div class="band"><h2>{esc(BC.BENEFIT_TITLE)}</h2><p class="d">{esc(BC.BENEFIT_DESC)}</p>{ben}</div>
<div class="ft"><p class="dp">{_deposit(ctx)}</p><div class="ct"><div><small>전화</small><b>{BC.PHONE}</b></div><div><small>카카오톡 ID</small><b>{BC.KAKAO}</b></div></div><p class="nt">{esc(BC.CONTACT_NOTE)}</p></div></div>"""
    return _page(css, body, "#E8E9E6")


# ═════════════════════ 2. bento · 벤토 그리드 ═════════════════════
# 한 장짜리 모듈 그리드. 소개+사진, 역/혜택, 룸 패널, 사진 줄, 사양/시설, 보증금/연락처가 타일로 맞물린다.
def bento(ctx):
    b, rooms = ctx["b"], ctx["rooms"]
    hero = _hero(ctx)
    rest = _rest(ctx, hero)
    ph = lambda fn, cls="": f'<div class="t ph {cls}"><img src="{_uri(ctx, fn)}" alt=""></div>'
    n = len(rest)
    if n >= 4:
        mid = "".join(ph(f[0], "s2") for f in rest[:3])
        wide = ph(rest[3][0], "s6 wd")
    elif n == 3:
        mid, wide = "".join(ph(f[0], "s2") for f in rest), ""
    elif n == 2:
        mid, wide = "".join(ph(f[0], "s3") for f in rest), ""
    elif n == 1:
        mid, wide = "", ph(rest[0][0], "s6 wd")
    else:
        mid = wide = ""
    extra = rest[4:]
    sts = "".join(
        f'<li><i style="background:{LINE_COLOR.get(l, "#888")}"></i><b>{esc(nm)}역</b><span>{esc(l)}</span><em>도보 {m}분</em></li>'
        for l, nm, m in b["stations"])
    ben = ""
    for lab, val in b["benefits"]:
        main, ex = _benefit(val)
        ben += (f'<div class="bv"><small>{esc(lab)}</small><b>{esc(main.replace("매월 ", ""))}</b>'
                + (f'<u>{esc(ex)}</u>' if ex else "") + '</div>')
    if rooms:
        rr = "".join(
            f'<div class="rm"><div class="t1"><b>{_floor(r)} {_name(r)}</b><u>{_area(r)}㎡</u></div><p>{_desc(r)}</p>'
            f'<div class="pr"><b>{_price(r)[0]}</b>{_price(r)[1]}</div></div>' for r in rooms)
        if len(rooms) == 1:
            rr = rr.replace('class="rm"', 'class="rm full"')
        rooms_html = f'<div class="rms">{rr}</div>'
    else:
        t, d, nt = _occ(ctx)
        rooms_html = f'<div class="oc"><b>{esc(t)}</b><p>{esc(d)}</p><small>{esc(nt)}</small></div>'
    lst = lambda L: "".join(f'<li><b>{esc(t)}</b><p>{esc(d)}</p></li>' for t, d in L)
    css = T("""
body{font-family:$paper;color:#14151A}
.g{max-width:720px;margin:0 auto;display:grid;grid-template-columns:repeat(6,1fr);gap:12px}
.t{background:#fff;border-radius:28px;padding:30px;min-width:0}
.s2{grid-column:span 2}.s3{grid-column:span 3}.s4{grid-column:span 4}.s6{grid-column:span 6}
.ph{padding:0;position:relative;overflow:hidden;min-height:190px;background:#CFD2DA}.ph img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}.wd{min-height:300px}
.tt{grid-column:span 4;grid-row:span 2}.tt .br{font-size:18px;font-weight:700;color:#6A6E7C}.tt h1{font-weight:800;font-size:84px;letter-spacing:-.07em;line-height:1.05;margin:2px 0 22px}
.tt p{font-size:16px;line-height:1.75;color:#454856;font-family:$sans;word-break:keep-all}
.tp{grid-column:span 2;grid-row:span 2;min-height:300px}
.st{grid-column:span 3;background:#14151A;color:#fff;padding:26px 28px}.st h3,.bn h3,.sp h3,.dp h3{font-size:17px;font-weight:800;margin-bottom:14px}
.st ul{list-style:none;padding:0}.st li{display:flex;align-items:center;gap:10px;padding:11px 0;border-top:1px solid rgba(255,255,255,.16);font-size:16px}
.st li i{width:11px;height:11px;border-radius:50%;flex:none}.st li b{font-weight:800}.st li span{font-size:13px;color:#A6A9B6}.st li em{margin-left:auto;font-style:normal;font-family:$sans;font-size:14px;font-weight:700}
.bn{grid-column:span 3;background:#4B4DF0;color:#fff;padding:26px 28px}.bn .d{font-family:$sans;font-size:13px;line-height:1.55;color:#D5D6FF;margin:-6px 0 14px;word-break:keep-all}
.bv{display:flex;align-items:baseline;gap:12px;padding:9px 0;border-top:1px solid rgba(255,255,255,.28)}.bv small{font-size:14px;font-weight:600;width:76px;color:#E4E5FF;font-family:$sans}.bv b{font-size:30px;font-weight:800;letter-spacing:-.05em}
.bv u{text-decoration:none;font-size:12.5px;font-weight:800;background:#fff;color:#4B4DF0;border-radius:99px;padding:2px 10px;font-family:$sans}
.rt{grid-column:span 6;padding:30px 30px 26px}.rt .hd{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:16px}.rt .hd h2{font-size:26px;font-weight:800;letter-spacing:-.05em}.rt .hd span{font-size:14px;color:#6A6E7C;font-family:$sans}
.rms{display:grid;grid-template-columns:1fr 1fr;gap:10px}.rm{background:#F1F2F6;border-radius:20px;padding:18px 20px 16px}.rm.full{grid-column:span 2}
.t1{display:flex;align-items:center;gap:10px}.t1 b{font-size:22px;font-weight:800;letter-spacing:-.04em}.t1 u{text-decoration:none;font-family:$sans;font-size:12.5px;font-weight:700;background:#fff;border-radius:99px;padding:2px 10px}
.rm p{font-family:$sans;font-size:13.5px;color:#5A5D6B;margin:6px 0 10px;min-height:20px}.pr{text-align:right;font-size:15px;font-weight:700}.pr b{font-size:34px;font-weight:800;letter-spacing:-.05em;color:#4B4DF0;margin-right:3px}
.oc{background:#F1F2F6;border-radius:20px;padding:34px;text-align:center}.oc b{font-size:22px}.oc p{font-family:$sans;margin:10px 0 6px}.oc small{font-family:$sans;color:#6A6E7C}
.sp{grid-column:span 3}.sp ul{list-style:none;padding:0}.sp li{padding:11px 0;border-top:1px solid #E4E6EC}.sp li b{font-size:15.5px;font-weight:800;letter-spacing:-.03em}
.sp li p{font-family:$sans;font-size:13px;line-height:1.55;color:#5A5D6B;margin-top:2px;word-break:keep-all}.sp .map{font-family:$sans;font-size:13px;line-height:1.55;background:#F1F2F6;border-radius:14px;padding:12px 14px;margin-top:12px}
.dp{grid-column:span 2;background:#DCDDFF;padding:26px 26px}.dp p{font-family:$sans;font-size:14.5px;line-height:1.65;color:#2A2B4A;word-break:keep-all}.dp b{font-size:26px;font-weight:800;display:block;letter-spacing:-.05em;margin:6px 0 2px}
.ct{grid-column:span 4;background:#14151A;color:#fff;padding:26px 30px}.ct h3{font-size:17px;font-weight:800;margin-bottom:10px}
.ct .r{display:flex;gap:34px}.ct small{display:block;font-family:$sans;font-size:13px;color:#A6A9B6}.ct b{font-size:30px;font-weight:800;letter-spacing:-.04em}.ct p{font-family:$sans;font-size:13px;color:#A6A9B6;margin-top:12px;line-height:1.55}
""", paper=PAPER, sans=SANS)
    body = f"""<div class="g">
<div class="t tt"><div class="br">이룸 스튜디오</div><h1>{esc(b['name'])}</h1><p>{'<br>'.join(esc(x) for x in b['intro'])}</p></div>
<div class="t tp ph"><img src="{_uri(ctx, hero[0])}" alt=""></div>
<div class="t st"><h3>가까운 역</h3><ul>{sts}</ul></div>
<div class="t bn"><h3>{esc(BC.BENEFIT_TITLE)}</h3><p class="d">{esc(BC.BENEFIT_DESC)}</p>{ben}</div>
<div class="t rt"><div class="hd"><h2>지금 입실 가능한 룸</h2><span>{esc(ctx['today'])} 기준</span></div>{rooms_html}</div>
{mid}
<div class="t sp"><h3>룸 사양</h3><ul>{lst(b['specs'])}</ul></div>
<div class="t sp"><h3>공용 시설</h3><ul>{lst(b['facilities'])}</ul>{_map_note(ctx, 'map')}</div>
{wide}{''.join(ph(f[0], 's6' if (len(extra) % 2 and i == len(extra) - 1) else 's3') for i, f in enumerate(extra))}
<div class="t dp"><h3>보증금</h3><b>{esc(b['deposit'][1])}</b><p>{esc((b['deposit'][0] + b['deposit'][2]).replace('보증금은 ', '').replace('으로', ''))}</p></div>
<div class="t ct"><h3>예약 · 문의</h3><div class="r"><div><small>전화</small><b>{BC.PHONE}</b></div><div><small>카카오톡 ID</small><b>{BC.KAKAO}</b></div></div><p>{esc(BC.CONTACT_NOTE)}</p></div></div>"""
    return _page(css, body, "#E6E7EC")


# ═════════════════════ 3. statement · 큰 문장 ═════════════════════
# 섹션마다 문장 하나를 크게. 위치→사진→소개→빈방→혜택→사진→시설→보증금→연락처
def _bold_nums(s):
    return re.sub(r"(\d+(?:\.\d+)?(?:개월|만 원|달|분|개|㎡))", r"<b>\1</b>", esc(s))


def statement(ctx):
    b, rooms = ctx["b"], ctx["rooms"]
    hero = _hero(ctx)
    rest = _rest(ctx, hero)
    nl, nn, nm = _nearest(ctx)
    others = [s for s in b["stations"] if s is not (nl, nn, nm) and s != (nl, nn, nm)]
    sub = " · ".join(f"{esc(n)}역 {m}분" for l, n, m in others) if others else f"{esc(nl)} {esc(nn)}역"
    sents = []
    for lab, val in b["benefits"]:
        main, ex = _benefit(val)
        amt = main.replace("-", "").strip()
        sents.append(f"{lab}이면 {amt} 할인" + (f", {ex}" if ex else ""))
    ben = "".join(f"<p>{_bold_nums(s)}</p>" for s in sents)
    if rooms:
        head = f"지금 {len(rooms)}개의 방이<br>비어 있어요."
        rr = "".join(
            f'<div class="rw"><div class="nm">{_name(r)}</div><div class="in"><b>{_floor(r)} · {_area(r)}㎡</b><p>{_desc(r)}</p></div>'
            f'<div class="pr"><b>{_price(r)[0]}</b>{_price(r)[1]}</div></div>' for r in rooms)
        sub_rooms = f"{esc(ctx['today'])} 기준 실시간 공실입니다."
    else:
        t, d, nt = _occ(ctx)
        head = "지금은 모든 방이<br>만실이에요."
        rr = f'<p class="oc">{esc(d)}<br><small>{esc(nt)}</small></p>'
        sub_rooms = f"{esc(ctx['today'])} 기준"
    lst = lambda L: "".join(f'<li><b>{esc(t)}</b><p>{esc(d)}</p></li>' for t, d in L)
    gal = _gallery(ctx, rest) if rest else ""
    css = T("""
body{font-family:$sans;color:#0E0E10}
.w{max-width:720px;margin:0 auto;background:#fff}
.bar{display:flex;justify-content:space-between;padding:28px 44px;font-size:15px;font-weight:700}.bar span{font-weight:400;color:#8A8A93}
.st{padding:90px 44px 84px}
h2{font-weight:900;font-size:60px;line-height:1.16;letter-spacing:-.065em;word-break:keep-all}
h2.m{font-size:46px}
.sub{font-size:19px;font-weight:300;color:#5E5E68;margin-top:26px;line-height:1.7;word-break:keep-all}
.full img{width:100%;display:block}
.intro{font-size:25px;font-weight:500;line-height:1.7;letter-spacing:-.045em;word-break:keep-all}
.rooms{padding:0 44px 90px}.rooms .rows{margin-top:46px;border-top:2px solid #0E0E10}
.rw{display:grid;grid-template-columns:150px 1fr auto;gap:18px;align-items:center;padding:26px 0;border-bottom:1px solid #D9D9DE}
.nm{font-weight:900;font-size:56px;letter-spacing:-.07em;line-height:1}
.in b{font-size:17px;font-weight:700}.in p{font-size:14px;color:#6E6E78;margin-top:3px;font-weight:300}
.pr{font-weight:900;font-size:19px;white-space:nowrap}.pr b{font-size:44px;letter-spacing:-.06em;margin-right:3px;color:#5B3DF5}
.oc{margin-top:40px;font-size:20px;font-weight:500;line-height:1.7}.oc small{font-size:14px;color:#6E6E78;font-weight:300}
.soft{background:#F3F2F8;padding:88px 44px}
.soft p{font-weight:300;font-size:36px;line-height:1.4;letter-spacing:-.05em;word-break:keep-all;margin-bottom:12px}.soft p b{font-weight:900}
.soft .sub{font-size:15px;margin-top:30px}
.gp{padding:0}.gp .gal{--gap:4px}
.lists{padding:96px 44px 20px}.lists h3{font-weight:900;font-size:34px;letter-spacing:-.06em;margin-bottom:22px;line-height:1.25}
.lists ul{list-style:none;padding:0;display:grid;grid-template-columns:1fr 1fr;gap:6px 36px;margin-bottom:78px}
.lists li{padding:14px 0 16px;border-top:1px solid #D9D9DE}.lists li b{font-size:18px;font-weight:700;letter-spacing:-.03em}.lists li p{font-size:14px;font-weight:300;line-height:1.6;color:#5E5E68;margin-top:3px;word-break:keep-all}
.lists .map{margin:-50px 0 70px;font-size:14.5px;font-weight:300;color:#5E5E68}
.dep{padding:24px 44px 96px}.dep h2{font-size:52px}.dep p{font-size:19px;font-weight:300;color:#5E5E68;margin-top:22px}
.ct{background:#0E0E10;color:#fff;padding:84px 44px 80px}.ct h2{font-size:46px}.ct .n{font-size:56px;font-weight:900;letter-spacing:-.06em;margin-top:34px;line-height:1.2}
.ct .n small{display:inline-block;width:92px;font-size:17px;font-weight:400;color:#9A9AA5;letter-spacing:0}.ct p{font-size:15px;font-weight:300;color:#9A9AA5;margin-top:30px}
""", sans=SANS, gap="4px")
    body = f"""<div class="w"><div class="bar"><div>이룸 스튜디오 {esc(b['name'])}</div><span>{esc(ctx['today'])}</span></div>
<div class="st"><h2>{esc(nn)}역에서<br>걸어서 {nm}분.</h2><p class="sub">{sub}</p></div>
<div class="full"><img src="{_uri(ctx, hero[0])}" alt=""></div>
<div class="st"><p class="intro">{'<br>'.join(esc(x) for x in b['intro'])}</p></div>
<div class="rooms"><h2>{head}</h2><p class="sub">{sub_rooms}</p><div class="rows">{rr}</div></div>
<div class="soft">{ben}<p class="sub">{esc(BC.BENEFIT_DESC)}</p></div>
<div class="gp">{gal}</div>
<div class="lists"><h3>룸 안에는</h3><ul>{lst(b['specs'])}</ul><h3>건물에는</h3><ul>{lst(b['facilities'])}</ul>{_map_note(ctx, 'map')}</div>
<div class="dep"><h2>보증금은<br>{esc(b['deposit'][1])}.</h2><p>{esc((b['deposit'][0] + '·' + b['deposit'][2]).replace('보증금은 ·', '').replace('으로 ', '').lstrip('·'))}</p></div>
<div class="ct"><h2>문의는 편하게<br>남겨주세요.</h2><div class="n"><small>전화</small>{BC.PHONE}<br><small>카톡</small>{BC.KAKAO}</div><p>{esc(BC.CONTACT_NOTE)}</p></div></div>"""
    return _page(css, body, "#fff")


# ═════════════════════ 4. gutter · 좌측 라벨 에디토리얼 ═════════════════════
# 섹션 이름이 왼쪽 여백에 서고 내용이 오른쪽에 붙는 표 같은 구성. 사진은 가운데서 전폭으로 끊어 준다.
def gutter(ctx):
    b, rooms = ctx["b"], ctx["rooms"]
    imgs = b["images"]
    sts = "".join(
        f'<div class="sr"><i style="background:{LINE_COLOR.get(l, "#888")}"></i><b>{esc(n)}역</b><span>{esc(l)}</span><em>도보 {m}분</em></div>'
        for l, n, m in b["stations"])
    if rooms:
        rr = "".join(
            f'<div class="rr"><b>{_floor(r)} {_name(r)}</b><span>{_area(r)}㎡</span><p>{_desc(r)}</p>'
            f'<div class="pr">{_price(r)[0]}<small>{_price(r)[1]}</small></div></div>' for r in rooms)
        rooms_html = f'<div class="rh"><span>룸</span><span>면적</span><span>설명</span><span style="text-align:right">월 사용료</span></div>{rr}'
    else:
        t, d, n = _occ(ctx)
        rooms_html = f'<div class="oc"><b>{esc(t)}</b><p>{esc(d)}</p><small>{esc(n)}</small></div>'
    ben = ""
    for lab, val in b["benefits"]:
        main, ex = _benefit(val)
        ben += (f'<div class="bv"><span>{esc(lab)}</span><b>{esc(main)}</b>' + (f'<u>{esc(ex)}</u>' if ex else '<u></u>') + '</div>')
    dl = lambda L: "".join(f'<div class="dl"><b>{esc(t)}</b><p>{esc(d)}</p></div>' for t, d in L)
    css = T("""
body{font-family:$kopub;color:#111}
.w{max-width:720px;margin:0 auto;background:#fff;padding:0 40px}
.top{display:flex;justify-content:space-between;align-items:center;padding:30px 0 0;font-size:14px}.top b{font-family:$kopubb;font-weight:400;font-size:15px}.top span{color:#777}
h1{font-family:$kopubb;font-weight:400;font-size:176px;line-height:.98;letter-spacing:-.09em;margin:36px 0 38px -8px}
.sec{display:grid;grid-template-columns:150px 1fr;padding:30px 0 34px;border-top:1.5px solid #111}
.lb{font-family:$kopubb;font-size:15px;display:flex;gap:8px;align-items:baseline}.lb:before{content:"";width:8px;height:8px;background:#E4007C;flex:none;transform:translateY(0)}
.sr{display:grid;grid-template-columns:14px 1fr auto auto;gap:12px;align-items:center;padding:11px 0;border-bottom:1px solid #DDD}.sr:first-child{padding-top:0}
.sr i{width:11px;height:11px;border-radius:50%}.sr b{font-family:$kopubb;font-weight:400;font-size:19px}.sr span{font-size:13px;color:#777}.sr em{font-style:normal;font-size:14px;min-width:70px;text-align:right}
.intro{font-size:19px;line-height:1.85;word-break:keep-all}
.rh,.rr{display:grid;grid-template-columns:92px 70px 1fr auto;gap:12px;align-items:baseline}
.rh{font-size:12px;color:#888;padding-bottom:10px;border-bottom:1px solid #111}
.rr{padding:20px 0;border-bottom:1px solid #DDD}.rr b{font-family:$kopubb;font-weight:400;font-size:19px}.rr span{font-size:14px;color:#555}.rr p{font-size:14px;color:#555;line-height:1.55}
.pr{font-family:$num;font-size:32px;font-weight:700;color:#E4007C;letter-spacing:-.02em;white-space:nowrap}.pr small{font-family:$kopub;font-size:13px;color:#111;margin-left:3px;font-weight:400}
.oc{padding:6px 0}.oc b{font-family:$kopubb;font-weight:400;font-size:21px}.oc p{margin:10px 0 6px;font-size:16px}.oc small{color:#777;font-size:13px}
.band{margin:0 -40px}.band .gal{--gap:3px}
.bv{display:grid;grid-template-columns:100px 1fr auto;gap:10px;align-items:baseline;padding:14px 0;border-bottom:1px solid #DDD}.bv:first-of-type{padding-top:0}
.bv span{font-size:14px;color:#555}.bv b{font-family:$kopubb;font-weight:400;font-size:26px;letter-spacing:-.04em}.bv u{text-decoration:none;font-size:12.5px;background:#E4007C;color:#fff;padding:3px 10px;border-radius:99px}
.bd{font-size:13.5px;color:#666;margin-bottom:14px;line-height:1.6}
.dl{padding:14px 0;border-bottom:1px solid #DDD}.dl:first-child{padding-top:0}.dl b{font-family:$kopubb;font-weight:400;font-size:17px}.dl p{font-size:14px;line-height:1.6;color:#555;margin-top:3px;word-break:keep-all}
.map{margin-top:14px;font-size:14px;color:#555;line-height:1.6}
.dep{font-size:17px;line-height:1.7}.dep b{font-family:$kopubb;font-weight:400;border-bottom:2px solid #E4007C}
.ct{display:grid;grid-template-columns:1fr 1fr;gap:16px}.ct small{display:block;font-size:13px;color:#777}.ct b{font-family:$num;font-size:36px;font-weight:700;letter-spacing:-.02em}.ct p{grid-column:1 / 3;font-size:14px;color:#555}
.last{border-bottom:1.5px solid #111;padding-bottom:44px;margin-bottom:40px}
""", kopub=KOPUB, kopubb=KOPUBB, num=NUM, gap="3px")
    sec = lambda label, inner, extra="": f'<div class="sec {extra}"><div class="lb">{label}</div><div>{inner}</div></div>'
    half = (len(imgs) + 1) // 2
    gal1 = _gallery(ctx, imgs[:half]) if imgs else ""
    gal2 = _gallery(ctx, imgs[half:]) if imgs[half:] else ""
    body = f"""<div class="w"><div class="top"><b>이룸 스튜디오</b><span>{esc(ctx['today'])}</span></div><h1>{esc(b['name'])}</h1>
{sec('위치', sts)}{sec('소개', f'<p class="intro">' + '<br>'.join(esc(x) for x in b['intro']) + '</p>')}
{sec('빈방', rooms_html)}
<div class="band">{gal1}</div><div style="height:30px"></div>
{sec('혜택', f'<p class="bd">{esc(BC.BENEFIT_DESC)}</p>' + ben)}
{sec('룸 사양', dl(b['specs']))}
{sec('공용 시설', dl(b['facilities']) + _map_note(ctx, 'map'))}
<div class="band">{gal2}</div><div style="height:30px"></div>
{sec('보증금', f'<p class="dep">{_deposit(ctx)}</p>')}
{sec('문의', f'<div class="ct"><div><small>전화</small><b>{BC.PHONE}</b></div><div><small>카카오톡 ID</small><b>{BC.KAKAO}</b></div><p>{esc(BC.CONTACT_NOTE)}</p></div>', 'last')}</div>"""
    return _page(css, body, "#fff")


# ═════════════════════ 5. chat · 상담 대화 ═════════════════════
# 문의가 오는 채널(카톡 상담)에 맞춰, 자주 묻는 질문에 스튜디오가 답하는 대화 형식.
def chat(ctx):
    b, rooms = ctx["b"], ctx["rooms"]
    imgs = b["images"]
    av = '<div class="av">이룸</div>'
    Q = lambda t: f'<div class="q"><div class="bb">{esc(t)}</div></div>'
    A = lambda inner, cls="": f'<div class="a">{av}<div class="bb {cls}">{inner}</div></div>'
    A2 = lambda inner, cls="": f'<div class="a"><div class="sp"></div><div class="bb {cls}">{inner}</div></div>'
    sts = "".join(
        f'<div class="ln"><i style="background:{LINE_COLOR.get(l, "#888")}"></i><b>{esc(n)}역</b><span>{esc(l)}</span><em>도보 {m}분</em></div>'
        for l, n, m in b["stations"])
    if rooms:
        rr = "".join(
            f'<div class="rm"><div><b>{_floor(r)} {_name(r)}</b><span>{_area(r)}㎡</span><p>{_desc(r)}</p></div>'
            f'<div class="pr">{_price(r)[0]}<small>{_price(r)[1]}</small></div></div>' for r in rooms)
        rooms_a = A(f'네, 지금 <b>{len(rooms)}개</b> 방이 비어 있어요.') + A2(rr, "wide") + A2(f'<span class="mut">{esc(ctx["today"])} 기준 실시간 공실이에요.</span>')
    else:
        t, d, n = _occ(ctx)
        rooms_a = A(f'<b>{esc(t)}</b>') + A2(esc(d)) + A2(f'<span class="mut">{esc(n)}</span>')
    ben = "".join(
        f'<div class="bv"><span>{esc(lab)}</span><b>{esc(_benefit(val)[0])}</b>' + (f'<u>{esc(_benefit(val)[1])}</u>' if _benefit(val)[1] else '') + '</div>'
        for lab, val in b["benefits"])
    lst = lambda L: "".join(f'<div class="li"><b>{esc(t)}</b><p>{esc(d)}</p></div>' for t, d in L)
    photos = A("네, 사진 보내드려요.") + (A2(_gallery(ctx, imgs), "pic") if imgs else "")
    css = T("""
body{font-family:$ui;color:#1B2233}
.w{max-width:720px;margin:0 auto;background:#E5EAF0;border-radius:30px;overflow:hidden}
.top{background:#fff;padding:22px 28px;display:flex;align-items:center;gap:14px;border-bottom:1px solid #D4DBE4}
.top .av{width:48px;height:48px;font-size:15px}.top b{font-size:19px;font-weight:700;display:block}.top span{font-size:13px;color:#6F7A8C}
.chip{text-align:center;margin:26px 0 6px}.chip span{display:inline-block;background:rgba(27,34,51,.10);color:#4F5A6E;font-size:13px;border-radius:99px;padding:4px 14px}
.msgs{padding:8px 24px 36px;display:flex;flex-direction:column;gap:9px}
.av{width:44px;height:44px;border-radius:50%;background:#1B2233;color:#F7D56B;font-family:$paper;font-weight:800;font-size:14px;display:grid;place-items:center;flex:none;letter-spacing:-.05em}
.q{display:flex;justify-content:flex-end;margin-top:22px}.a{display:flex;gap:10px;align-items:flex-start}.sp{width:44px;flex:none}
.bb{padding:14px 18px;border-radius:20px;font-size:16px;line-height:1.65;max-width:520px;word-break:keep-all}
.q .bb{background:#1B2233;color:#fff;border-bottom-right-radius:6px}
.a .bb{background:#fff;border-top-left-radius:6px;box-shadow:0 2px 8px rgba(27,34,51,.07)}
.a .bb b{font-weight:700}.mut{font-size:13.5px;color:#6F7A8C}
.wide{width:520px;max-width:520px;padding:6px 20px}.pic{padding:6px;width:520px}.pic .gal{--gap:6px}.pic img{border-radius:14px}
.rm{display:flex;justify-content:space-between;align-items:center;gap:16px;padding:15px 0;border-top:1px solid #E7EBF1}.rm:first-child{border-top:0}
.rm b{font-size:18px;font-weight:700}.rm span{font-size:13px;color:#6F7A8C;margin-left:8px}.rm p{font-size:13.5px;color:#4F5A6E;margin-top:2px}
.pr{font-family:$num;font-size:32px;font-weight:700;color:#1B2233;white-space:nowrap}.pr small{font-family:$ui;font-size:14px;margin-left:3px;font-weight:600}
.ln{display:flex;align-items:center;gap:10px;padding:5px 0;font-size:16px}.ln i{width:10px;height:10px;border-radius:50%;flex:none}.ln b{font-weight:700}.ln span{font-size:13px;color:#6F7A8C}.ln em{font-style:normal;margin-left:auto;padding-left:24px;font-weight:600;font-size:14px}
.li{padding:11px 0;border-top:1px solid #E7EBF1}.li:first-child{border-top:0;padding-top:4px}.li b{font-size:15.5px;font-weight:700}.li p{font-size:13.5px;line-height:1.55;color:#4F5A6E;margin-top:2px}
.bv{display:flex;align-items:baseline;gap:12px;padding:8px 0}.bv span{font-size:14px;color:#6F7A8C;width:74px}.bv b{font-size:22px;font-weight:700}.bv u{text-decoration:none;font-size:12.5px;font-weight:700;background:#F7D56B;color:#1B2233;border-radius:99px;padding:2px 10px}
.ct b{font-family:$num;font-size:30px;font-weight:700;letter-spacing:-.01em;display:block}.ct small{font-size:13px;color:#6F7A8C}.ct div+div{margin-top:12px}
.map{font-size:13.5px;color:#4F5A6E;margin-top:10px;padding-top:10px;border-top:1px solid #E7EBF1}
""", ui=UI, paper=PAPER, num=NUM, gap="6px")
    body = f"""<div class="w"><div class="top"><div class="av">이룸</div><div><b>이룸 스튜디오 {esc(b['name'])}</b><span>24시간 문의 가능</span></div></div>
<div class="chip"><span>{esc(ctx['today'])}</span></div><div class="msgs">
{Q('지금 입실할 수 있는 방 있어요?')}{rooms_a}
{Q(f"{b['name']}은 어디에 있어요?")}{A(f'<b>이룸 스튜디오 {esc(b["name"])}</b>이에요. 가까운 역은 이래요.')}{A2(sts, 'wide')}{A2('<br>'.join(esc(x) for x in b['intro']))}
{Q('방 사진 볼 수 있을까요?')}{photos}
{Q('룸에는 뭐가 갖춰져 있어요?')}{A(lst(b['specs']), 'wide')}
{Q('공용 시설도 있나요?')}{A(lst(b['facilities']) + _map_note(ctx, 'map'), 'wide')}
{Q('오래 쓰면 할인되나요?')}{A(f'네! <b>{esc(BC.BENEFIT_TITLE)}</b>가 있어요.')}{A2(ben + f'<p class="mut" style="margin-top:6px">{esc(BC.BENEFIT_DESC)}</p>', 'wide')}
{Q('보증금은 얼마예요?')}{A(_deposit(ctx))}
{Q('예약은 어떻게 해요?')}{A('전화나 카카오톡으로 편하게 연락 주세요.')}{A2(f'<div class="ct"><div><small>전화</small><b>{BC.PHONE}</b></div><div><small>카카오톡 ID</small><b>{BC.KAKAO}</b></div></div>', 'wide')}{A2(f'<span class="mut">{esc(BC.CONTACT_NOTE)}</span>')}
</div></div>"""
    return _page(css, body, "#C9D2DD")


# ═════════════════════ 6. route · 찾아오는 길 타임라인 ═════════════════════
# 역 → 도착 → 빈방 → 룸 안 → 건물 → 혜택/보증금 → 문의. 실제로 이어지는 순서라서 세로 레일에 마디로 꿴다.
def route(ctx):
    b, rooms = ctx["b"], ctx["rooms"]
    hero = _hero(ctx)
    rest = _rest(ctx, hero)
    nl, nn, nm = _nearest(ctx)
    others = [s for s in b["stations"] if s != (nl, nn, nm)]
    chips = "".join(
        f'<span class="chip"><i style="background:{LINE_COLOR.get(l, "#888")}"></i>{esc(n)}역 {m}분</span>' for l, n, m in others)
    if rooms:
        rr = "".join(
            f'<div class="rm"><div><b>{_floor(r)} {_name(r)}</b><span>{_area(r)}㎡</span><p>{_desc(r)}</p></div>'
            f'<div class="pr">{_price(r)[0]}<small>{_price(r)[1]}</small></div></div>' for r in rooms)
        rooms_html = rr
    else:
        t, d, n = _occ(ctx)
        rooms_html = f'<div class="oc"><b>{esc(t)}</b><p>{esc(d)}</p><small>{esc(n)}</small></div>'
    ben = ""
    for lab, val in b["benefits"]:
        main, ex = _benefit(val)
        ben += (f'<div class="bv"><span>{esc(lab)}</span><b>{esc(main)}</b>' + (f'<u>{esc(ex)}</u>' if ex else '') + '</div>')
    lst = lambda L: "".join(f'<li><b>{esc(t)}</b><p>{esc(d)}</p></li>' for t, d in L)
    k = (len(rest) + 1) // 2
    g1 = _gallery(ctx, rest[:k]) if rest[:k] else ""
    g2 = _gallery(ctx, rest[k:]) if rest[k:] else ""
    css = T("""
body{font-family:$sans;color:#0B2E38}
.w{max-width:720px;margin:0 auto;padding:34px 30px 44px;background:#EAF1F4;border-radius:30px}
.hd{padding:0 0 38px 2px}.hd span{font-size:17px;font-weight:700;color:#4F7380}.hd h1{font-family:$paper;font-weight:800;font-size:112px;letter-spacing:-.07em;line-height:1.05;margin:4px 0 8px}.hd em{font-style:normal;font-size:14px;color:#6F8B96}
.tl{position:relative}.tl:before{content:"";position:absolute;left:25px;top:14px;bottom:14px;width:4px;border-radius:2px;background:#B7CCD5}
.st{position:relative;padding:0 0 50px 84px}.st:last-child{padding-bottom:0}
.nd{position:absolute;left:10px;top:0;width:34px;height:34px;border-radius:50%;border:8px solid #EAF1F4;box-shadow:0 0 0 3px currentColor;background:currentColor}
.st h2{font-family:$paper;font-weight:800;font-size:30px;letter-spacing:-.05em;line-height:1.25;margin:0 0 14px}.st h2 u{text-decoration:none;font-size:14px;font-weight:700;color:#fff;border-radius:99px;padding:3px 11px;margin-left:10px;vertical-align:4px;letter-spacing:0}
.chips{display:flex;gap:8px;flex-wrap:wrap}.chip{background:#fff;border-radius:99px;padding:8px 16px 8px 12px;font-size:15px;font-weight:500;display:flex;align-items:center;gap:8px}.chip i{width:10px;height:10px;border-radius:50%}
.hero{display:block;width:100%;height:320px;object-fit:cover;border-radius:20px;margin-bottom:18px}
.intro{font-size:16.5px;line-height:1.8;word-break:keep-all;color:#1F4452}
.box{background:#fff;border-radius:20px;padding:6px 24px}
.rm{display:flex;justify-content:space-between;align-items:center;gap:16px;padding:18px 0;border-bottom:1px solid #E1EAEE}.rm:last-child{border:0}
.rm b{font-family:$paper;font-weight:800;font-size:22px;letter-spacing:-.04em}.rm span{font-size:14px;color:#6F8B96;margin-left:10px}.rm p{font-size:14px;color:#4F7380;margin-top:3px}
.pr{font-family:$num;font-size:40px;font-weight:700;color:#0E8C8C;letter-spacing:-.02em;white-space:nowrap}.pr small{font-family:$sans;font-size:14px;color:#0B2E38;margin-left:3px;font-weight:400}
.oc{padding:22px 0}.oc b{font-family:$paper;font-weight:800;font-size:22px}.oc p{margin:8px 0 6px;font-size:16px}.oc small{color:#6F8B96;font-size:13px}
.ph{margin-top:16px}.ph .gal{--gap:6px}.ph img{border-radius:12px}
.lst{list-style:none;padding:0}.lst li{padding:12px 0;border-bottom:1px solid #D4E2E7}.lst li:first-child{padding-top:0}.lst b{font-size:16.5px;font-weight:700}.lst p{font-size:14px;line-height:1.6;color:#4F7380;margin-top:2px;word-break:keep-all}
.map{font-size:14px;line-height:1.6;color:#4F7380;margin-top:12px;background:#fff;border-radius:12px;padding:12px 14px}
.bd{font-size:14px;color:#4F7380;line-height:1.6;margin-bottom:10px}
.bv{display:flex;align-items:baseline;gap:12px;background:#fff;border-radius:16px;padding:14px 20px;margin-bottom:8px}.bv span{font-size:14px;color:#6F8B96;width:78px}.bv b{font-family:$paper;font-weight:800;font-size:26px;letter-spacing:-.04em}.bv u{text-decoration:none;font-size:12.5px;font-weight:700;background:#0E8C8C;color:#fff;border-radius:99px;padding:2px 10px}
.dep{font-size:17px;line-height:1.7;margin-top:14px}.dep b{font-family:$paper;font-weight:800;font-size:24px;letter-spacing:-.04em;color:#0E8C8C}
.ct{background:#0B2E38;color:#fff;border-radius:22px;padding:26px 28px}.ct small{display:block;font-size:13px;color:#9CB8C2}.ct b{font-family:$num;font-size:38px;font-weight:700;letter-spacing:-.02em;display:block;margin-bottom:12px}.ct p{font-size:14px;color:#9CB8C2;line-height:1.6}
""", sans=SANS, paper=PAPER, num=NUM)
    ln = LINE_COLOR.get(nl, "#888")
    body = f"""<div class="w"><div class="hd"><span>이룸 스튜디오</span><h1>{esc(b['name'])}</h1><em>{esc(ctx['today'])} 기준</em></div><div class="tl">
<div class="st" style="color:{ln}"><i class="nd"></i><h2 style="color:#0B2E38">{esc(nn)}역에서 도보 {nm}분<u style="background:{ln}">{esc(nl)}</u></h2><div class="chips">{chips}</div></div>
<div class="st" style="color:#0E8C8C"><i class="nd"></i><h2 style="color:#0B2E38">{esc(b['name'])} 도착</h2><img class="hero" src="{_uri(ctx, hero[0])}" alt=""><p class="intro">{'<br>'.join(esc(x) for x in b['intro'])}</p></div>
<div class="st" style="color:#0E8C8C"><i class="nd"></i><h2 style="color:#0B2E38">지금 비어 있는 룸</h2><div class="box">{rooms_html}</div></div>
<div class="st" style="color:#0E8C8C"><i class="nd"></i><h2 style="color:#0B2E38">룸 안에는</h2><ul class="lst">{lst(b['specs'])}</ul><div class="ph">{g1}</div></div>
<div class="st" style="color:#0E8C8C"><i class="nd"></i><h2 style="color:#0B2E38">건물에는</h2><ul class="lst">{lst(b['facilities'])}</ul>{_map_note(ctx, 'map')}<div class="ph">{g2}</div></div>
<div class="st" style="color:#0E8C8C"><i class="nd"></i><h2 style="color:#0B2E38">{esc(BC.BENEFIT_TITLE)}</h2><p class="bd">{esc(BC.BENEFIT_DESC)}</p>{ben}<p class="dep">{_deposit(ctx)}</p></div>
<div class="st" style="color:#0B2E38"><i class="nd"></i><h2>문의</h2><div class="ct"><small>전화</small><b>{BC.PHONE}</b><small>카카오톡 ID</small><b>{BC.KAKAO}</b><p>{esc(BC.CONTACT_NOTE)}</p></div></div>
</div></div>"""
    return _page(css, body, "#C8D8DF")


# ═════════════════════ 7. blocks · 컬러 블록 ═════════════════════
# 전폭 색 띠를 쌓는 포스터형. 띠마다 색이 바뀌고 룸은 파스텔 타일, 사진은 흰 띠에 모은다.
def blocks(ctx):
    b, rooms = ctx["b"], ctx["rooms"]
    hero = _hero(ctx)
    rest = _rest(ctx, hero)
    sts = "".join(f'<span class="pill"><i style="background:{LINE_COLOR.get(l, "#888")}"></i>{esc(n)}역<em>도보 {m}분</em></span>' for l, n, m in b["stations"])
    pas = ["#FFE27A", "#BFEBD3", "#FFC9D6", "#CDE8F6"]
    if rooms:
        tiles = "".join(
            f'<div class="tile" style="background:{pas[i % 4]}"><b>{_floor(r)} {_name(r)}</b><span>{_area(r)}㎡ · {_desc(r)}</span>'
            f'<div class="pr">{_price(r)[0]}<small>{_price(r)[1]}</small></div></div>' for i, r in enumerate(rooms))
        if len(rooms) % 2:
            tiles = tiles[:tiles.rfind('<div class="tile"')] + tiles[tiles.rfind('<div class="tile"'):].replace('class="tile"', 'class="tile full"', 1)
        rooms_html = f'<div class="tiles">{tiles}</div>'
    else:
        t, d, n = _occ(ctx)
        rooms_html = f'<div class="oc"><b>{esc(t)}</b><p>{esc(d)}</p><small>{esc(n)}</small></div>'
    ben = ""
    for lab, val in b["benefits"]:
        main, ex = _benefit(val)
        ben += (f'<div class="bv"><span>{esc(lab)}</span><b>{esc(main)}</b>' + (f'<u>{esc(ex)}</u>' if ex else '') + '</div>')
    lst = lambda L: "".join(f'<li><b>{esc(t)}</b><p>{esc(d)}</p></li>' for t, d in L)
    css = T("""
body{font-family:$sans;color:#14213D}
.w{max-width:720px;margin:0 auto;background:#fff}
.s{padding:44px 44px 48px}
.s1{background:#FF5B3A;padding-top:34px}.s1 .top{display:flex;justify-content:space-between;font-size:16px;font-weight:700}.s1 .top span{font-weight:400}
.s1 h1{font-family:$paper;font-weight:800;font-size:188px;letter-spacing:-.09em;line-height:1;margin:34px 0 30px -8px;color:#fff}
.pills{display:flex;gap:8px;flex-wrap:wrap}.pill{background:#fff;border-radius:99px;padding:9px 18px 9px 14px;font-size:16px;font-weight:700;display:flex;align-items:center;gap:9px}.pill i{width:11px;height:11px;border-radius:50%}.pill em{font-style:normal;font-weight:400;font-size:14px;color:#5A6378}
.hero{display:block;width:100%;height:440px;object-fit:cover}
.s2{background:#CDE8F6}.s2 p{font-family:$paper;font-weight:700;font-size:25px;line-height:1.6;letter-spacing:-.04em;word-break:keep-all}
.h{font-family:$paper;font-weight:800;font-size:40px;letter-spacing:-.06em;line-height:1.15;margin-bottom:6px}.sub{font-size:14px;color:#5A6378;margin-bottom:24px}
.tiles{display:grid;grid-template-columns:1fr 1fr;gap:12px}.tile{padding:24px 24px 20px;display:flex;flex-direction:column;min-height:206px}.tile.full{grid-column:span 2;min-height:170px}
.tile b{font-family:$paper;font-weight:800;font-size:30px;letter-spacing:-.05em}.tile span{font-size:14px;line-height:1.5;margin-top:4px;color:#2B3858}
.pr{margin-top:auto;padding-top:14px;font-family:$paper;font-weight:800;font-size:60px;letter-spacing:-.06em;line-height:1}.pr small{font-size:18px;margin-left:4px;letter-spacing:0}
.oc{background:#FFE27A;padding:30px}.oc b{font-family:$paper;font-weight:800;font-size:28px;letter-spacing:-.05em}.oc p{margin:10px 0 8px;font-size:17px}.oc small{font-size:13.5px;color:#2B3858}
.s3{padding:0}.s3 .gal{--gap:4px}
.s4{background:#14213D;color:#fff}.s4 .h{color:#fff}.s4 .sub{color:#A9B4D0}
.bv{display:flex;align-items:center;gap:14px;border-top:1px solid rgba(255,255,255,.22);padding:16px 0}.bv span{width:96px;font-size:15px;color:#A9B4D0}.bv b{font-family:$paper;font-weight:800;font-size:38px;letter-spacing:-.06em;color:#FFE27A}.bv u{text-decoration:none;font-size:13px;font-weight:800;background:#FFE27A;color:#14213D;border-radius:99px;padding:3px 12px;margin-left:auto}
.cols{display:grid;grid-template-columns:1fr 1fr}.cols .s{padding:40px 30px 44px}.c1{background:#BFEBD3}.c2{background:#FFC9D6}
.cols .h{font-size:28px}.lst{list-style:none;padding:0;margin-top:16px}.lst li{padding:11px 0;border-top:1px solid rgba(20,33,61,.18)}.lst b{font-size:15.5px;font-weight:800}.lst p{font-size:13px;line-height:1.55;color:#2B3858;margin-top:2px;word-break:keep-all}
.map{font-size:13px;line-height:1.55;margin-top:12px;padding-top:12px;border-top:1px solid rgba(20,33,61,.18)}
.s5{background:#FFE27A;padding:44px}.s5 .h{margin-bottom:12px}.s5 p{font-size:18px;line-height:1.7}.s5 b{font-family:$paper;font-weight:800;font-size:30px;letter-spacing:-.05em}
.s6{background:#FF5B3A}.s6 .h{margin-bottom:18px}.s6 small{display:block;font-size:14px;font-weight:700}.s6 b{font-family:$num;font-size:56px;font-weight:700;letter-spacing:-.03em;line-height:1.15;display:block;margin-bottom:10px}.s6 p{font-size:14px;margin-top:8px;line-height:1.6}
""", sans=SANS, paper=PAPER, num=NUM)
    body = f"""<div class="w">
<div class="s s1"><div class="top">이룸 스튜디오<span>{esc(ctx['today'])}</span></div><h1>{esc(b['name'])}</h1><div class="pills">{sts}</div></div>
<img class="hero" src="{_uri(ctx, hero[0])}" alt="">
<div class="s s2"><p>{'<br>'.join(esc(x) for x in b['intro'])}</p></div>
<div class="s"><div class="h">지금 입실 가능한 룸</div><div class="sub">{esc(ctx['today'])} 기준</div>{rooms_html}</div>
<div class="s3">{_gallery(ctx, rest) if rest else ''}</div>
<div class="s s4"><div class="h">{esc(BC.BENEFIT_TITLE)}</div><div class="sub">{esc(BC.BENEFIT_DESC)}</div>{ben}</div>
<div class="cols"><div class="s c1"><div class="h">룸 사양</div><ul class="lst">{lst(b['specs'])}</ul></div><div class="s c2"><div class="h">공용 시설</div><ul class="lst">{lst(b['facilities'])}</ul>{_map_note(ctx, 'map')}</div></div>
<div class="s5"><div class="h">보증금</div><p>{_deposit(ctx)}</p></div>
<div class="s s6"><div class="h">문의</div><small>전화</small><b>{BC.PHONE}</b><small>카카오톡 ID</small><b>{BC.KAKAO}</b><p>{esc(BC.CONTACT_NOTE)}</p></div></div>"""
    return _page(css, body, "#14213D")


# ═════════════════════ 8. vertical · 세로쓰기 ═════════════════════
# 지점명과 섹션 이름을 세로쓰기로 세운 조용한 레이아웃. 먹색 + 주홍 한 점.
def vertical(ctx):
    b, rooms = ctx["b"], ctx["rooms"]
    hero = _hero(ctx)
    rest = _rest(ctx, hero)
    sts = "".join(
        f'<div class="sr"><i style="background:{LINE_COLOR.get(l, "#888")}"></i><b>{esc(n)}역</b><span>{esc(l)}</span><em>도보 {m}분</em></div>'
        for l, n, m in b["stations"])
    if rooms:
        rr = "".join(
            f'<div class="rr"><b>{_floor(r)} {_name(r)}</b><span>{_area(r)}㎡</span><p>{_desc(r)}</p>'
            f'<div class="pr">{_price(r)[0]}<small>{_price(r)[1]}</small></div></div>' for r in rooms)
        rooms_html = rr
    else:
        t, d, n = _occ(ctx)
        rooms_html = f'<div class="oc"><b>{esc(t)}</b><p>{esc(d)}</p><small>{esc(n)}</small></div>'
    ben = ""
    for lab, val in b["benefits"]:
        main, ex = _benefit(val)
        ben += (f'<div class="bv"><span>{esc(lab)}</span><b>{esc(main)}</b>' + (f'<u>{esc(ex)}</u>' if ex else '') + '</div>')
    lst = lambda L: "".join(f'<li><b>{esc(t)}</b><p>{esc(d)}</p></li>' for t, d in L)
    k = (len(rest) + 1) // 2
    g1 = _gallery(ctx, rest[:k]) if rest[:k] else ""
    g2 = _gallery(ctx, rest[k:]) if rest[k:] else ""
    css = T("""
body{font-family:$kopub;color:#1C1C1C}
.w{max-width:720px;margin:0 auto;background:#F2F2EF;padding:36px 40px 50px}
.top{display:flex;justify-content:space-between;font-size:14px;color:#6A6A66}.top b{font-family:$kopubb;font-weight:400;color:#1C1C1C;font-size:15px}
.hd{display:grid;grid-template-columns:190px 1fr;gap:26px;margin:30px 0 8px}
.hd h1{font-family:$kopubb;font-weight:400;writing-mode:vertical-rl;font-size:168px;line-height:1;letter-spacing:-.05em;margin:0;color:#1C1C1C;justify-self:center}
.hd img{display:block;width:100%;height:560px;object-fit:cover}
.hd .in{grid-column:2}
.intro{font-size:16.5px;line-height:1.85;word-break:keep-all;margin-top:18px;padding-left:2px}
.sc{display:grid;grid-template-columns:64px 1fr;border-top:1px solid #1C1C1C;padding:30px 0 36px;margin-top:34px}
.lab{writing-mode:vertical-rl;font-family:$kopubb;font-size:17px;letter-spacing:.35em;display:flex;align-items:center;gap:10px}.lab:before{content:"";width:7px;height:7px;border-radius:50%;background:#D9381E;flex:none}
.sr{display:grid;grid-template-columns:14px 1fr auto auto;gap:12px;align-items:center;padding:11px 0;border-bottom:1px solid #D6D6D1}.sr:first-child{padding-top:0}
.sr i{width:11px;height:11px;border-radius:50%}.sr b{font-family:$kopubb;font-weight:400;font-size:20px}.sr span{font-size:13px;color:#6A6A66}.sr em{font-style:normal;font-size:14px;min-width:70px;text-align:right}
.rr{display:grid;grid-template-columns:auto auto 1fr auto;gap:6px 16px;align-items:baseline;padding:20px 0;border-bottom:1px solid #D6D6D1}.rr:first-child{padding-top:0}
.rr b{font-family:$kopubb;font-weight:400;font-size:21px}.rr span{font-size:14px;color:#6A6A66}.rr p{font-size:14px;color:#55554F;grid-column:1 / 4;grid-row:2}.rr .pr{grid-column:4;grid-row:1 / 3;align-self:center}
.pr{font-family:$num;font-size:38px;font-weight:700;color:#D9381E;letter-spacing:-.02em;white-space:nowrap}.pr small{font-family:$kopub;font-size:13px;color:#1C1C1C;margin-left:3px;font-weight:400}
.oc b{font-family:$kopubb;font-weight:400;font-size:22px}.oc p{margin:10px 0 6px;font-size:16px}.oc small{color:#6A6A66;font-size:13px}
.ph .gal{--gap:6px}
.pic{margin:34px 0 0}
.bd{font-size:13.5px;color:#55554F;line-height:1.6;margin-bottom:14px}
.bv{display:grid;grid-template-columns:96px 1fr auto;gap:10px;align-items:baseline;padding:13px 0;border-bottom:1px solid #D6D6D1}.bv span{font-size:14px;color:#55554F}.bv b{font-family:$kopubb;font-weight:400;font-size:26px;letter-spacing:-.04em}.bv u{text-decoration:none;font-size:12.5px;background:#D9381E;color:#fff;padding:3px 10px;border-radius:99px}
.lst{list-style:none;padding:0}.lst li{padding:14px 0;border-bottom:1px solid #D6D6D1}.lst li:first-child{padding-top:0}.lst b{font-family:$kopubb;font-weight:400;font-size:17px}.lst p{font-size:14px;line-height:1.6;color:#55554F;margin-top:3px;word-break:keep-all}
.map{margin-top:14px;font-size:14px;line-height:1.6;color:#55554F}
.dep{font-size:18px;line-height:1.7}.dep b{font-family:$kopubb;font-weight:400;font-size:28px;color:#D9381E}
.ct{display:grid;grid-template-columns:1fr 1fr;gap:12px}.ct small{display:block;font-size:13px;color:#6A6A66}.ct b{font-family:$num;font-size:36px;font-weight:700;letter-spacing:-.02em}.ct p{grid-column:1 / 3;font-size:14px;color:#55554F}
.last{border-bottom:1px solid #1C1C1C}
""", kopub=KOPUB, kopubb=KOPUBB, num=NUM)
    sec = lambda label, inner, extra="": f'<div class="sc {extra}"><div class="lab">{label}</div><div>{inner}</div></div>'
    body = f"""<div class="w"><div class="top"><b>이룸 스튜디오</b><span>{esc(ctx['today'])}</span></div>
<div class="hd"><h1>{esc(b['name'])}</h1><img src="{_uri(ctx, hero[0])}" alt=""><div class="in"><p class="intro">{'<br>'.join(esc(x) for x in b['intro'])}</p></div></div>
{sec('위치', sts)}{sec('빈방', rooms_html)}
{('<div class="ph">' + g1 + '</div>') if g1 else ''}
{sec('혜택', f'<p class="bd">{esc(BC.BENEFIT_DESC)}</p>' + ben)}{sec('룸 사양', f'<ul class="lst">{lst(b["specs"])}</ul>')}
{('<div class="ph">' + g2 + '</div>') if g2 else ''}
{sec('공용 시설', f'<ul class="lst">{lst(b["facilities"])}</ul>' + _map_note(ctx, 'map'))}{sec('보증금', f'<p class="dep">{_deposit(ctx)}</p>')}
{sec('문의', f'<div class="ct"><div><small>전화</small><b>{BC.PHONE}</b></div><div><small>카카오톡 ID</small><b>{BC.KAKAO}</b></div><p>{esc(BC.CONTACT_NOTE)}</p></div>', 'last')}</div>"""
    return _page(css, body, "#DADAD5")


THEMES = {"lookbook": lookbook, "bento": bento, "statement": statement, "gutter": gutter, "chat": chat,
          "route": route, "blocks": blocks, "vertical": vertical}
THEME_ORDER = list(THEMES)


def render(theme, branch, today, rooms, next_date=None, img_root=None):
    ctx = dict(b=BC.BRANCHES[branch], key=branch, today=today, rooms=rooms or [], next_date=next_date,
               img_root=Path(img_root) if img_root else Path(__file__).resolve().parent / "img")
    return THEMES[theme](ctx)


# ───────────────────────── 샘플 렌더 ─────────────────────────
MOCK = [
    {"floor": "3층", "name": "9호", "area": 5.76, "price": 460000, "description": "기둥 있는 룸"},
    {"floor": "3층", "name": "13호", "area": 3.9, "price": 460000, "description": "창문 있는 룸"},
    {"floor": "3층", "name": "19호", "area": 5.94, "price": 550000, "description": "보컬 및 미디 작업 추천"},
    {"floor": "4층", "name": "21호", "area": 4.2, "price": 480000, "description": "개인 악기 연습 추천"},
]

if __name__ == "__main__":  # python eroom_themes.py [지점 ...]  -> theme_samples/<테마>_<지점>.png  (봉천은 만실로 렌더)
    import sys
    from playwright.sync_api import sync_playwright
    out = Path(__file__).resolve().parent / "theme_samples"
    out.mkdir(exist_ok=True)
    with sync_playwright() as p:
        br = p.chromium.launch(channel="chrome", headless=True)
        pg = br.new_page(viewport={"width": 760, "height": 100}, device_scale_factor=1.5)
        for bk in sys.argv[1:] or ["samsung"]:
            for t in THEME_ORDER:
                f = out / f"{t}_{bk}.html"
                f.write_text(render(t, bk, "26-12-04", [] if bk == "bongcheon" else MOCK, "2026-12-20"), encoding="utf-8")
                pg.goto(f.as_uri())
                pg.wait_for_timeout(400)
                pg.screenshot(path=str(out / f"{t}_{bk}.png"), full_page=True)
                print("ok", t, bk)
        br.close()
