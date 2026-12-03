"""이룸 스튜디오 뮬 홍보 이미지 테마 8종 (V1/V2 공용). 색만 다른 게 아니라 구조(섹션 순서·배치)가 전부 다르다.

render(theme, branch, today, rooms, next_date=None, img_root=None) -> 완성된 HTML 문자열
  theme  : lookbook(사진 중심 룩북) / bento(벤토 그리드) / statement(큰 문장) / gutter(좌측 라벨 에디토리얼) / duet(좌우 교차)
         / route(찾아오는 길 타임라인) / invite(가운데 정렬 초대장) / vertical(세로쓰기)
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
.t{background:#fff;border-radius:20px;padding:30px;min-width:0}
.s2{grid-column:span 2}.s3{grid-column:span 3}.s4{grid-column:span 4}.s6{grid-column:span 6}
.ph{padding:0;position:relative;overflow:hidden;min-height:190px;background:#CFD2DA}.ph img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}.wd{min-height:300px}
.tt{grid-column:span 4;grid-row:span 2}.tt .br{font-size:18px;font-weight:700;color:#6A6E7C}.tt h1{font-weight:600;font-size:84px;letter-spacing:-.07em;line-height:1.05;margin:2px 0 22px}
.tt p{font-size:16px;line-height:1.75;color:#454856;font-family:$sans;word-break:keep-all}
.tp{grid-column:span 2;grid-row:span 2;min-height:300px}
.st{grid-column:span 3;background:#14151A;color:#fff;padding:26px 28px}.st h3,.bn h3,.sp h3,.dp h3{font-size:17px;font-weight:600;margin-bottom:14px}
.st ul{list-style:none;padding:0}.st li{display:flex;align-items:center;gap:10px;padding:11px 0;border-top:1px solid rgba(255,255,255,.16);font-size:16px}
.st li i{width:11px;height:11px;border-radius:50%;flex:none}.st li b{font-weight:600}.st li span{font-size:13px;color:#A6A9B6}.st li em{margin-left:auto;font-style:normal;font-family:$sans;font-size:14px;font-weight:700}
.bn{grid-column:span 3;background:#1D3557;color:#fff;padding:26px 28px}.bn .d{font-family:$sans;font-size:13px;line-height:1.55;color:#C3CFE2;margin:-6px 0 14px;word-break:keep-all}
.bv{display:flex;align-items:baseline;gap:12px;padding:9px 0;border-top:1px solid rgba(255,255,255,.28)}.bv small{font-size:14px;font-weight:600;width:76px;color:#D3DCEB;font-family:$sans}.bv b{font-size:30px;font-weight:600;letter-spacing:-.05em}
.bv u{text-decoration:none;font-size:12.5px;font-weight:600;background:#fff;color:#1D3557;border-radius:99px;padding:2px 10px;font-family:$sans}
.rt{grid-column:span 6;padding:30px 30px 26px}.rt .hd{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:16px}.rt .hd h2{font-size:26px;font-weight:600;letter-spacing:-.05em}.rt .hd span{font-size:14px;color:#6A6E7C;font-family:$sans}
.rms{display:grid;grid-template-columns:1fr 1fr;gap:10px}.rm{background:#F3F1EC;border-radius:14px;padding:18px 20px 16px}.rm.full{grid-column:span 2}
.t1{display:flex;align-items:center;gap:10px}.t1 b{font-size:22px;font-weight:600;letter-spacing:-.04em}.t1 u{text-decoration:none;font-family:$sans;font-size:12.5px;font-weight:700;background:#fff;border-radius:99px;padding:2px 10px}
.rm p{font-family:$sans;font-size:13.5px;color:#5A5D6B;margin:6px 0 10px;min-height:20px}.pr{text-align:right;font-size:15px;font-weight:700}.pr b{font-size:34px;font-weight:600;letter-spacing:-.05em;color:#1D3557;margin-right:3px}
.oc{background:#F3F1EC;border-radius:20px;padding:34px;text-align:center}.oc b{font-size:22px}.oc p{font-family:$sans;margin:10px 0 6px}.oc small{font-family:$sans;color:#6A6E7C}
.sp{grid-column:span 3}.sp ul{list-style:none;padding:0}.sp li{padding:11px 0;border-top:1px solid #E6E3DC}.sp li b{font-size:15.5px;font-weight:600;letter-spacing:-.03em}
.sp li p{font-family:$sans;font-size:13px;line-height:1.55;color:#5A5D6B;margin-top:2px;word-break:keep-all}.sp .map{font-family:$sans;font-size:13px;line-height:1.55;background:#F3F1EC;border-radius:14px;padding:12px 14px;margin-top:12px}
.dp{grid-column:span 2;background:#DDE2EA;padding:26px 26px}.dp p{font-family:$sans;font-size:14.5px;line-height:1.65;color:#1D2B45;word-break:keep-all}.dp b{font-size:26px;font-weight:600;display:block;letter-spacing:-.05em;margin:6px 0 2px}
.ct{grid-column:span 4;background:#14151A;color:#fff;padding:26px 30px}.ct h3{font-size:17px;font-weight:600;margin-bottom:10px}
.ct .r{display:flex;gap:34px}.ct small{display:block;font-family:$sans;font-size:13px;color:#A6A9B6}.ct b{font-size:30px;font-weight:600;letter-spacing:-.04em}.ct p{font-family:$sans;font-size:13px;color:#A6A9B6;margin-top:12px;line-height:1.55}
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
    return _page(css, body, "#E8E6E1")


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
.pr{font-weight:900;font-size:19px;white-space:nowrap}.pr b{font-size:44px;letter-spacing:-.06em;margin-right:3px;color:#1D3557}
.oc{margin-top:40px;font-size:20px;font-weight:500;line-height:1.7}.oc small{font-size:14px;color:#6E6E78;font-weight:300}
.soft{background:#F1F0EC;padding:88px 44px}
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
.lb{font-family:$kopubb;font-size:15px;display:flex;gap:8px;align-items:baseline}.lb:before{content:"";width:8px;height:8px;background:#17181A;flex:none;transform:translateY(0)}
.sr{display:grid;grid-template-columns:14px 1fr auto auto;gap:12px;align-items:center;padding:11px 0;border-bottom:1px solid #DDD}.sr:first-child{padding-top:0}
.sr i{width:11px;height:11px;border-radius:50%}.sr b{font-family:$kopubb;font-weight:400;font-size:19px}.sr span{font-size:13px;color:#777}.sr em{font-style:normal;font-size:14px;min-width:70px;text-align:right}
.intro{font-size:19px;line-height:1.85;word-break:keep-all}
.rh,.rr{display:grid;grid-template-columns:92px 70px 1fr auto;gap:12px;align-items:baseline}
.rh{font-size:12px;color:#888;padding-bottom:10px;border-bottom:1px solid #111}
.rr{padding:20px 0;border-bottom:1px solid #DDD}.rr b{font-family:$kopubb;font-weight:400;font-size:19px}.rr span{font-size:14px;color:#555}.rr p{font-size:14px;color:#555;line-height:1.55}
.pr{font-family:$num;font-size:32px;font-weight:700;color:#17181A;letter-spacing:-.02em;white-space:nowrap}.pr small{font-family:$kopub;font-size:13px;color:#111;margin-left:3px;font-weight:400}
.oc{padding:6px 0}.oc b{font-family:$kopubb;font-weight:400;font-size:21px}.oc p{margin:10px 0 6px;font-size:16px}.oc small{color:#777;font-size:13px}
.band{margin:0 -40px}.band .gal{--gap:3px}
.bv{display:grid;grid-template-columns:100px 1fr auto;gap:10px;align-items:baseline;padding:14px 0;border-bottom:1px solid #DDD}.bv:first-of-type{padding-top:0}
.bv span{font-size:14px;color:#555}.bv b{font-family:$kopubb;font-weight:400;font-size:26px;letter-spacing:-.04em}.bv u{text-decoration:none;font-size:12.5px;background:#17181A;color:#fff;padding:3px 10px;border-radius:99px}
.bd{font-size:13.5px;color:#666;margin-bottom:14px;line-height:1.6}
.dl{padding:14px 0;border-bottom:1px solid #DDD}.dl:first-child{padding-top:0}.dl b{font-family:$kopubb;font-weight:400;font-size:17px}.dl p{font-size:14px;line-height:1.6;color:#555;margin-top:3px;word-break:keep-all}
.map{margin-top:14px;font-size:14px;color:#555;line-height:1.6}
.dep{font-size:17px;line-height:1.7}.dep b{font-family:$kopubb;font-weight:400;border-bottom:2px solid #17181A}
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


# ═════════════════════ 5. duet · 좌우 교차 ═════════════════════
# 사진 칸과 글 칸이 번갈아 서는 2단 구성. 색은 먹색과 회백 두 가지뿐.
def duet(ctx):
    b, rooms = ctx["b"], ctx["rooms"]
    hero = _hero(ctx)
    rest = _rest(ctx, hero)
    pics = [hero] + rest[:3]
    more = rest[3:]
    sts = "".join(
        f'<div class="sr"><i style="background:{LINE_COLOR.get(l, "#888")}"></i><b>{esc(n)}역</b><span>{esc(l)}</span><em>도보 {m}분</em></div>'
        for l, n, m in b["stations"])
    if rooms:
        rr = "".join(
            f'<div class="rr"><div><b>{_floor(r)} {_name(r)}</b><span>{_area(r)}㎡</span><p>{_desc(r)}</p></div>'
            f'<div class="pr">{_price(r)[0]}<small>{_price(r)[1]}</small></div></div>' for r in rooms)
    else:
        t, d, n = _occ(ctx)
        rr = f'<div class="oc"><b>{esc(t)}</b><p>{esc(d)}</p><small>{esc(n)}</small></div>'
    ben = ""
    for lab, val in b["benefits"]:
        main, ex = _benefit(val)
        ben += (f'<div class="bv"><span>{esc(lab)}</span><b>{esc(main)}</b>' + (f'<u>{esc(ex)}</u>' if ex else '') + '</div>')
    lst = lambda L: "".join(f'<li><b>{esc(t)}</b><p>{esc(d)}</p></li>' for t, d in L)
    css = T("""
body{font-family:$sans;color:#1A1A1A}
.w{max-width:720px;margin:0 auto;background:#F1F0EC}
.bar{display:flex;justify-content:space-between;padding:26px 36px;font-size:14px;color:#77766F}.bar b{color:#1A1A1A;font-weight:500}
.r{display:grid;grid-template-columns:1fr 1fr;min-height:420px}.r.one{grid-template-columns:1fr}
.ph{position:relative;min-height:420px;background:#D9D7D1}.ph img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.tx{padding:44px 36px 44px;display:flex;flex-direction:column;justify-content:center;min-width:0}
h1{font-family:$paper;font-weight:500;font-size:76px;letter-spacing:-.07em;line-height:1.05;margin-bottom:22px}
h2{font-family:$paper;font-weight:500;font-size:28px;letter-spacing:-.05em;margin-bottom:6px}.sub{font-size:13px;color:#77766F;margin-bottom:18px}
.sr{display:grid;grid-template-columns:12px 1fr auto auto;gap:9px;align-items:center;padding:8px 0;border-top:1px solid #D6D4CE;font-size:15px}.sr i{width:9px;height:9px;border-radius:50%}.sr span{font-size:12px;color:#77766F}.sr em{font-style:normal;font-size:13px;min-width:52px;text-align:right}
.intro{font-size:14.5px;line-height:1.85;color:#3A3A37;word-break:keep-all;margin-top:18px}
.rr{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:14px 0;border-top:1px solid #D6D4CE}.rr b{font-family:$paper;font-weight:500;font-size:19px;letter-spacing:-.03em}.rr span{font-size:12.5px;color:#77766F;margin-left:8px}.rr p{font-size:12.5px;color:#55544F;margin-top:2px}
.pr{font-family:$num;font-size:31px;font-weight:600;letter-spacing:-.02em;white-space:nowrap}.pr small{font-family:$sans;font-size:12px;font-weight:400;margin-left:2px}
.oc b{font-family:$paper;font-weight:500;font-size:20px}.oc p{font-size:14px;margin:10px 0 6px}.oc small{font-size:12px;color:#77766F;line-height:1.6;display:block}
.lst{list-style:none;padding:0}.lst li{padding:11px 0;border-top:1px solid #D6D4CE}.lst b{font-size:14.5px;font-weight:600}.lst p{font-size:12.5px;line-height:1.6;color:#55544F;margin-top:2px;word-break:keep-all}
.map{font-size:12.5px;line-height:1.6;color:#55544F;margin-top:10px}
.strip{padding:0}.strip .gal{--gap:2px}
.dk{background:#1A1A1A;color:#F1F0EC;display:grid;grid-template-columns:1fr 1.25fr;gap:30px;padding:56px 36px}
.dk h2{color:#fff}.dk .sub{color:#A5A49C;line-height:1.7;margin:10px 0 0}
.bv{display:flex;align-items:baseline;gap:12px;border-top:1px solid rgba(255,255,255,.18);padding:15px 0}.bv span{font-size:13px;color:#A5A49C;width:64px}.bv b{font-family:$paper;font-weight:500;font-size:24px;letter-spacing:-.04em}.bv u{text-decoration:none;font-size:11.5px;border:1px solid rgba(255,255,255,.5);border-radius:99px;padding:2px 10px;margin-left:auto}
.dc{display:grid;grid-template-columns:1fr 1.25fr}.dc .tx{padding:48px 36px}.dc .l{border-right:1px solid #D6D4CE}.dep{font-size:15px;line-height:1.75}.dep b{font-family:$paper;font-weight:500;font-size:34px;letter-spacing:-.05em;display:block}
.ct small{display:block;font-size:12px;color:#77766F;margin-top:10px}.ct b{font-family:$num;font-size:30px;font-weight:600;letter-spacing:-.02em}.ct p{font-size:12.5px;color:#77766F;margin-top:14px;line-height:1.6}
""", sans=SANS, paper=PAPER, num=NUM)
    p = lambda i: f'<div class="ph"><img src="{_uri(ctx, pics[i][0])}" alt=""></div>' if i < len(pics) else ""

    def row(photo, text, flip=False):
        if not photo:
            return f'<div class="r one">{text}</div>'
        return f'<div class="r">{text}{photo}</div>' if flip else f'<div class="r">{photo}{text}</div>'
    t1 = f'<div class="tx"><h1>{esc(b["name"])}</h1>{sts}<p class="intro">{"<br>".join(esc(x) for x in b["intro"])}</p></div>'
    t2 = f'<div class="tx"><h2>지금 입실 가능한 룸</h2><div class="sub">{esc(ctx["today"])} 기준</div>{rr}</div>'
    t3 = f'<div class="tx"><h2>룸 사양</h2><div class="sub">&nbsp;</div><ul class="lst">{lst(b["specs"])}</ul></div>'
    t4 = f'<div class="tx"><h2>공용 시설</h2><div class="sub">&nbsp;</div><ul class="lst">{lst(b["facilities"])}</ul>{_map_note(ctx, "map")}</div>'
    body = f"""<div class="w"><div class="bar"><b>이룸 스튜디오</b><span>{esc(ctx['today'])}</span></div>
{row(p(0), t1)}{row(p(1), t2, True)}{row(p(2), t3)}{row(p(3), t4, True)}
{('<div class="strip">' + _gallery(ctx, more) + '</div>') if more else ''}
<div class="dk"><div><h2>{esc(BC.BENEFIT_TITLE)}</h2><p class="sub">{esc(BC.BENEFIT_DESC)}</p></div><div>{ben}</div></div>
<div class="dc"><div class="tx l"><h2>보증금</h2><p class="dep" style="margin-top:12px">{_deposit(ctx)}</p></div><div class="tx ct"><h2>문의</h2><small>전화</small><b>{BC.PHONE}</b><small>카카오톡 ID</small><b>{BC.KAKAO}</b><p>{esc(BC.CONTACT_NOTE)}</p></div></div></div>"""
    return _page(css, body, "#D9D7D1")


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
body{font-family:$sans;color:#17211F}
.w{max-width:720px;margin:0 auto;padding:34px 30px 44px;background:#F4F5F3;border-radius:0}
.hd{padding:0 0 38px 2px}.hd span{font-size:17px;font-weight:700;color:#5E6A66}.hd h1{font-family:$paper;font-weight:600;font-size:112px;letter-spacing:-.07em;line-height:1.05;margin:4px 0 8px}.hd em{font-style:normal;font-size:14px;color:#8A948F}
.tl{position:relative}.tl:before{content:"";position:absolute;left:26px;top:14px;bottom:14px;width:2px;background:#C9CFCB}
.st{position:relative;padding:0 0 50px 84px}.st:last-child{padding-bottom:0}
.nd{position:absolute;left:17px;top:6px;width:20px;height:20px;border-radius:50%;border:5px solid #F4F5F3;box-shadow:0 0 0 2px currentColor;background:currentColor}
.st h2{font-family:$paper;font-weight:600;font-size:30px;letter-spacing:-.05em;line-height:1.25;margin:0 0 14px}.st h2 u{text-decoration:none;font-size:14px;font-weight:700;color:#fff;border-radius:99px;padding:3px 11px;margin-left:10px;vertical-align:4px;letter-spacing:0}
.chips{display:flex;gap:8px;flex-wrap:wrap}.chip{background:#fff;border-radius:99px;padding:8px 16px 8px 12px;font-size:15px;font-weight:500;display:flex;align-items:center;gap:8px}.chip i{width:10px;height:10px;border-radius:50%}
.hero{display:block;width:100%;height:320px;object-fit:cover;border-radius:4px;margin-bottom:18px}
.intro{font-size:16.5px;line-height:1.8;word-break:keep-all;color:#2B3733}
.box{background:#fff;border-radius:4px;padding:6px 24px}
.rm{display:flex;justify-content:space-between;align-items:center;gap:16px;padding:18px 0;border-bottom:1px solid #E1E4E1}.rm:last-child{border:0}
.rm b{font-family:$paper;font-weight:600;font-size:22px;letter-spacing:-.04em}.rm span{font-size:14px;color:#8A948F;margin-left:10px}.rm p{font-size:14px;color:#5E6A66;margin-top:3px}
.pr{font-family:$num;font-size:40px;font-weight:700;color:#24564B;letter-spacing:-.02em;white-space:nowrap}.pr small{font-family:$sans;font-size:14px;color:#17211F;margin-left:3px;font-weight:400}
.oc{padding:22px 0}.oc b{font-family:$paper;font-weight:600;font-size:22px}.oc p{margin:8px 0 6px;font-size:16px}.oc small{color:#8A948F;font-size:13px}
.ph{margin-top:16px}.ph .gal{--gap:6px}.ph img{border-radius:3px}
.lst{list-style:none;padding:0}.lst li{padding:12px 0;border-bottom:1px solid #D9DDDA}.lst li:first-child{padding-top:0}.lst b{font-size:16.5px;font-weight:700}.lst p{font-size:14px;line-height:1.6;color:#5E6A66;margin-top:2px;word-break:keep-all}
.map{font-size:14px;line-height:1.6;color:#5E6A66;margin-top:12px;background:#fff;border-radius:3px;padding:12px 14px}
.bd{font-size:14px;color:#5E6A66;line-height:1.6;margin-bottom:10px}
.bv{display:flex;align-items:baseline;gap:12px;background:#fff;border-radius:4px;padding:14px 20px;margin-bottom:8px}.bv span{font-size:14px;color:#8A948F;width:78px}.bv b{font-family:$paper;font-weight:600;font-size:26px;letter-spacing:-.04em}.bv u{text-decoration:none;font-size:12.5px;font-weight:700;background:#24564B;color:#fff;border-radius:99px;padding:2px 10px}
.dep{font-size:17px;line-height:1.7;margin-top:14px}.dep b{font-family:$paper;font-weight:600;font-size:24px;letter-spacing:-.04em;color:#24564B}
.ct{background:#17211F;color:#fff;border-radius:4px;padding:26px 28px}.ct small{display:block;font-size:13px;color:#9FAAA5}.ct b{font-family:$num;font-size:38px;font-weight:700;letter-spacing:-.02em;display:block;margin-bottom:12px}.ct p{font-size:14px;color:#9FAAA5;line-height:1.6}
""", sans=SANS, paper=PAPER, num=NUM)
    ln = LINE_COLOR.get(nl, "#888")
    body = f"""<div class="w"><div class="hd"><span>이룸 스튜디오</span><h1>{esc(b['name'])}</h1><em>{esc(ctx['today'])} 기준</em></div><div class="tl">
<div class="st" style="color:{ln}"><i class="nd"></i><h2 style="color:#17211F">{esc(nn)}역에서 도보 {nm}분<u style="background:{ln}">{esc(nl)}</u></h2><div class="chips">{chips}</div></div>
<div class="st" style="color:#24564B"><i class="nd"></i><h2 style="color:#17211F">{esc(b['name'])} 도착</h2><img class="hero" src="{_uri(ctx, hero[0])}" alt=""><p class="intro">{'<br>'.join(esc(x) for x in b['intro'])}</p></div>
<div class="st" style="color:#24564B"><i class="nd"></i><h2 style="color:#17211F">지금 비어 있는 룸</h2><div class="box">{rooms_html}</div></div>
<div class="st" style="color:#24564B"><i class="nd"></i><h2 style="color:#17211F">룸 안에는</h2><ul class="lst">{lst(b['specs'])}</ul><div class="ph">{g1}</div></div>
<div class="st" style="color:#24564B"><i class="nd"></i><h2 style="color:#17211F">건물에는</h2><ul class="lst">{lst(b['facilities'])}</ul>{_map_note(ctx, 'map')}<div class="ph">{g2}</div></div>
<div class="st" style="color:#24564B"><i class="nd"></i><h2 style="color:#17211F">{esc(BC.BENEFIT_TITLE)}</h2><p class="bd">{esc(BC.BENEFIT_DESC)}</p>{ben}<p class="dep">{_deposit(ctx)}</p></div>
<div class="st" style="color:#17211F"><i class="nd"></i><h2>문의</h2><div class="ct"><small>전화</small><b>{BC.PHONE}</b><small>카카오톡 ID</small><b>{BC.KAKAO}</b><p>{esc(BC.CONTACT_NOTE)}</p></div></div>
</div></div>"""
    return _page(css, body, "#E3E5E2")


# ═════════════════════ 7. invite · 가운데 정렬 초대장 ═════════════════════
# 좁은 한 줄 기둥에 모든 것을 가운데로 세운다. 장식 없이 여백과 가는 선만 쓴다.
def invite(ctx):
    b, rooms = ctx["b"], ctx["rooms"]
    hero = _hero(ctx)
    rest = _rest(ctx, hero)
    sts = "".join(f'<span><i style="background:{LINE_COLOR.get(l, "#888")}"></i>{esc(n)}역 도보 {m}분</span>' for l, n, m in b["stations"])
    if rooms:
        rr = "".join(
            f'<div class="rm"><b>{_floor(r)} {_name(r)}</b><span>{_area(r)}㎡ · {_desc(r)}</span>'
            f'<div class="pr">{_price(r)[0]}<small>{_price(r)[1]}</small></div></div>' for r in rooms)
    else:
        t, d, n = _occ(ctx)
        rr = f'<div class="rm"><b>{esc(t)}</b><span>{esc(d)}</span><small>{esc(n)}</small></div>'
    ben = ""
    for lab, val in b["benefits"]:
        main, ex = _benefit(val)
        ben += f'<div class="bv"><span>{esc(lab)}</span><b>{esc(main)}</b>' + (f'<u>{esc(ex)}</u>' if ex else '') + '</div>'
    lst = lambda L: "".join(f'<div class="it"><b>{esc(t)}</b><p>{esc(d)}</p></div>' for t, d in L)
    css = T("""
body{font-family:$kopub;color:#1F2433}
.w{max-width:720px;margin:0 auto;background:#fff;padding:78px 0 84px;text-align:center}
.in{padding:0 96px}
.sm{font-size:15px;letter-spacing:.14em;color:#6C7080}
h1{font-family:$paper;font-weight:300;font-size:104px;letter-spacing:-.08em;line-height:1.1;margin:14px 0 8px}
.dt{font-size:13px;color:#9A9CA8}
.sts{display:flex;justify-content:center;flex-wrap:wrap;gap:6px 0;margin:34px 0 46px;font-size:15px}.sts span{padding:0 18px;display:flex;align-items:center;gap:8px}.sts span+span{border-left:1px solid #CFD1D8}.sts i{width:8px;height:8px;border-radius:50%}
.hero{display:block;width:100%;height:430px;object-fit:cover}
.intro{font-size:17px;line-height:2.05;word-break:keep-all;margin:50px 0 0}
.hr{width:36px;height:1px;background:#1F2433;margin:62px auto 46px;border:0}
h2{font-family:$paper;font-weight:500;font-size:22px;letter-spacing:-.04em;margin-bottom:6px}.sub{font-size:13px;color:#9A9CA8;margin-bottom:26px}
.rm{padding:22px 0;border-top:1px solid #E3E4E8}.rm:last-child{border-bottom:1px solid #E3E4E8}.rm b{display:block;font-family:$paper;font-weight:500;font-size:22px;letter-spacing:-.04em}.rm span{display:block;font-size:13.5px;color:#6C7080;margin-top:3px}.rm small{display:block;font-size:12px;color:#9A9CA8;margin-top:8px;line-height:1.7}
.pr{font-family:$num;font-size:36px;font-weight:300;letter-spacing:-.01em;margin-top:8px}.pr small{display:inline;font-family:$kopub;font-size:13px;color:#1F2433;margin-left:3px}
.pics{margin:62px 0 0}.pics .gal{--gap:4px}
.it{padding:16px 0}.it b{font-family:$kopubb;font-weight:400;font-size:16px}.it p{font-size:13.5px;line-height:1.7;color:#6C7080;margin-top:3px;word-break:keep-all}
.map{font-size:13px;line-height:1.7;color:#6C7080;margin-top:14px}
.bd{font-size:13.5px;color:#6C7080;line-height:1.7;margin-bottom:18px;word-break:keep-all}
.bv{padding:12px 0}.bv span{display:block;font-size:12.5px;color:#9A9CA8}.bv b{font-family:$paper;font-weight:400;font-size:30px;letter-spacing:-.05em}.bv u{text-decoration:none;display:inline-block;font-size:12px;border:1px solid #1F2433;border-radius:99px;padding:1px 10px;margin-left:10px;vertical-align:5px}
.dep{font-size:16px;line-height:1.8}.dep b{font-family:$paper;font-weight:500;font-size:34px;letter-spacing:-.05em;display:block;margin:4px 0}
.ct small{display:block;font-size:12.5px;color:#9A9CA8;margin-top:12px}.ct b{font-family:$num;font-size:38px;font-weight:300;letter-spacing:-.01em}.ct p{font-size:12.5px;color:#9A9CA8;margin-top:22px;line-height:1.7}
""", kopub=KOPUB, kopubb=KOPUBB, paper=PAPER, num=NUM)
    body = f"""<div class="w"><div class="in"><div class="sm">이룸 스튜디오</div><h1>{esc(b['name'])}</h1><div class="dt">{esc(ctx['today'])}</div>
<div class="sts">{sts}</div></div>
<img class="hero" src="{_uri(ctx, hero[0])}" alt="">
<div class="in"><p class="intro">{'<br>'.join(esc(x) for x in b['intro'])}</p>
<hr class="hr"><h2>지금 입실 가능한 룸</h2><div class="sub">{esc(ctx['today'])} 기준</div>{rr}
{('<div class="pics">' + _gallery(ctx, rest) + '</div>') if rest else ''}
<hr class="hr"><h2>룸 사양</h2><div style="height:14px"></div>{lst(b['specs'])}
<hr class="hr"><h2>공용 시설</h2><div style="height:14px"></div>{lst(b['facilities'])}{_map_note(ctx, 'map')}
<hr class="hr"><h2>{esc(BC.BENEFIT_TITLE)}</h2><p class="bd">{esc(BC.BENEFIT_DESC)}</p>{ben}
<hr class="hr"><h2>보증금</h2><p class="dep">{_deposit(ctx)}</p>
<hr class="hr"><h2>문의</h2><div class="ct"><small>전화</small><b>{BC.PHONE}</b><small>카카오톡 ID</small><b>{BC.KAKAO}</b><p>{esc(BC.CONTACT_NOTE)}</p></div></div></div>"""
    return _page(css, body, "#DCDDE1")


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


THEMES = {"lookbook": lookbook, "bento": bento, "statement": statement, "gutter": gutter, "duet": duet,
          "route": route, "invite": invite, "vertical": vertical}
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
