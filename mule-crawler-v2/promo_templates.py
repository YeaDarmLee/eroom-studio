"""Render the five approved V2 promotions using the selected branch's content."""
from html import escape
from pathlib import Path

import branch_content as content

BASE = Path(__file__).resolve().parent

THEMES = {
    "01-patchbay": "패치베이",
    "02-contact-sheet": "콘택트 시트",
    "03-ticket": "입실 티켓",
    "04-record-sleeve": "레코드 슬리브",
    "05-window-sign": "윈도 사인",
}

CSS = (BASE / "promo_templates.css").read_text(encoding="utf-8")
THEME_ORDER = tuple(THEMES)


def photo(img_root, branch, branch_name, filename):
    src = (img_root / branch / filename).as_uri()
    return f'<img src="{escape(src)}" alt="이룸 스튜디오 {escape(branch_name)} 내부 사진">'


def stations(data):
    return " · ".join(f"{line} {name}역 도보 {minutes}분" for line, name, minutes in data["stations"])


def room_card(room):
    floor = str(room.get("floor") or "").strip()
    if floor.isdecimal():
        floor += "층"
    area = room.get("area")
    area_text = f"{area:g}㎡" if area and area > 0 else "문의"
    price = room.get("price")
    price_text = f"{price:,}<small>원</small>" if price and price > 0 else "문의"
    description = (room.get("description") or "").strip()
    feature = (f'<div class="room-feature"><dt>방 특징</dt><dd>{escape(description)}</dd></div>'
               if description else "")
    return f"""<li>
        <header class="room-heading"><h3>{escape(str(room['name']))}</h3>
            {'<span>' + escape(floor) + '</span>' if floor else ''}
        </header>
        <dl class="room-details">
            <div class="price"><dt>월 사용료</dt><dd>{price_text}</dd></div>
            <div class="area"><dt>면적</dt><dd>{area_text}</dd></div>
            {feature}
        </dl>
    </li>"""


def availability(rooms, next_date):
    if not rooms:
        note = f"입실 가능 예정일 {escape(next_date)}" if next_date else "입실 예정일은 문의해 주세요."
        return f'<div class="occupied"><strong>현재 만실</strong><p>{note}</p><p>입실 대기 문의를 받습니다.</p></div>'
    return '<ul class="rooms">' + "".join(room_card(room) for room in rooms) + "</ul>"


def booking(data):
    return '<dl class="conditions">' + "".join(
        f"<div><dt>{escape(label)}</dt><dd>{escape(value)}</dd></div>"
        for label, value in [("보증금", data["deposit"][1]), *data["benefits"]]
    ) + "</dl>"


def details(data):
    groups = []
    for heading, items in [("룸 사양", data["specs"]), ("공용 시설 및 주변", data["facilities"])]:
        rows = "".join(f"<div><dt>{escape(label)}</dt><dd>{escape(note)}</dd></div>"
                       for label, note in items)
        groups.append(f'<div><h3>{heading}</h3><dl class="features">{rows}</dl></div>')
    if data.get("map_note"):
        groups.append(f'<p class="map-note">{escape(data["map_note"])}</p>')
    return '<div class="branch-features">' + "".join(groups) + "</div>"


def inquiry():
    return (f'<div class="reach"><div><span>전화·문자</span><strong>{content.PHONE}</strong></div>'
            f'<div><span>카카오톡 ID</span><strong>{content.KAKAO}</strong></div></div>')


def patchbay(title, access, status, rooms, terms, features, contact, photos):
    return f"""
    <header class="console">{title}{access}</header>
    <section class="signal vacancies">{status}{rooms}</section>
    <section class="control"><div><h2>연습실 설비</h2>{features}</div>{photos[0]}</section>
    <section class="channel"><h2>계약 조건</h2>{terms}</section>
    <footer><h2>입실 문의</h2>{contact}</footer>"""


def contact_sheet(title, access, status, rooms, terms, features, contact, photos):
    return f"""
    <header class="mast">{title}{access}</header>
    <div class="film" role="group" aria-label="지점 내부 사진">{''.join(photos[:2])}</div>
    <section class="inventory vacancies">{status}{rooms}</section>
    <section class="caption"><h2>연습실 설비</h2>{features}</section>
    {('<div class="film" role="group" aria-label="지점 내부 사진">' + ''.join(photos[2:]) + '</div>') if photos[2:] else ''}
    <section class="caption"><h2>계약 조건</h2>{terms}</section>
    <footer><h2>입실 문의</h2>{contact}</footer>"""


def ticket(title, access, status, rooms, terms, features, contact, photos):
    return f"""
    <div class="ticket-stock">
        <header class="ticket-head">{title}{access}</header>
        <section class="perforation vacancies">{status}{rooms}</section>
        <section class="perforation"><h2>계약 조건</h2>{terms}</section>
        <section class="after"><h2>연습실 설비</h2>{features}
            <div class="pair">{''.join(photos[:2])}</div></section>
        <footer class="perforation stub"><h2>입실 문의</h2>{contact}</footer>
    </div>"""


def record_sleeve(title, access, status, rooms, terms, features, contact, photos):
    return f"""
    <header class="sleeve"><div class="cover">{title}{access}{photos[0]}</div>
        <div class="record" aria-hidden="true"></div></header>
    <section class="tracks vacancies">{status}{rooms}</section>
    <section class="liner"><h2>연습실 설비</h2>{features}{''.join(photos[1:2])}</section>
    <footer><h2>계약 조건</h2>{terms}<h2>입실 문의</h2>{contact}</footer>"""


def window_sign(title, access, status, rooms, terms, features, contact, photos):
    return f"""
    <header>{title}{access}</header>
    <section class="placard vacancies">{status}{rooms}</section>
    <section class="window"><div>{photos[0]}{''.join(photos[2:3] or photos[1:2])}</div>
        <h2>연습실 설비</h2>{features}</section>
    <section class="end"><h2>계약 조건</h2>{terms}</section>
    <footer class="sign-contact"><h2>입실 문의</h2>{contact}</footer>"""


DESIGNS = dict(zip(THEMES, [patchbay, contact_sheet, ticket, record_sleeve, window_sign]))


def render(theme, branch, today, rooms, next_date=None, *, img_root):
    data = content.BRANCHES[branch]
    logo = BASE / "assets" / "eroom_logo_removebg.png"
    if not logo.is_file():
        logo = BASE.parent / "app" / "static" / "logo" / logo.name
    img_root = Path(img_root).resolve()
    title = (f'<p class="brand"><img src="{escape(logo.as_uri())}" '
             'alt="" width="44" height="44">이룸 스튜디오</p>'
             f'<h1>{escape(data["name"])}<span>음악 연습실</span></h1>')
    access = (f'<div class="branch-intro"><p class="station">{escape(stations(data))}</p>'
              f'<p>{escape(" ".join(data["intro"]))}</p></div>')
    count = f'<strong>{len(rooms)}개 방</strong>' if rooms else ""
    heading = "입실 가능한 방" if rooms else "입실 대기 안내"
    status = (f'<header class="availability-head"><h2>{heading}</h2>'
              f'<div>{count}<time datetime="{escape(today)}">{escape(today)} 기준</time></div></header>')
    body = DESIGNS[theme](title, access, status, availability(rooms, next_date),
                          booking(data), details(data), inquiry(),
                          [photo(img_root, branch, data["name"], filename)
                           for filename, _, _ in data["images"][:4]])
    return f"""<!doctype html>
<html lang="ko">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{THEMES[theme]} · {data["name"]}</title><style>{CSS}</style></head>
<body><main class="poster {theme[3:]}">{body}</main></body>
</html>
"""
