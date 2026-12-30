const { planFor, available } = require("./plans.cjs");
const fs = require("node:fs"),
  path = require("node:path");
const style =
  fs.readFileSync(path.join(__dirname, "promo.css"), "utf8") +
  fs.readFileSync(path.join(__dirname, "designs.css"), "utf8");
const font = fs
  .readFileSync(
    path.join(
      __dirname,
      "node_modules/pretendard/dist/web/variable/woff2/PretendardVariable.woff2",
    ),
  )
  .toString("base64");
const logo =
  '<svg width="33" height="26" viewBox="0 0 33 26" fill="none" stroke="currentColor" stroke-width="4" stroke-linecap="round"><path d="M3 11v5m7-10v15M17 3v20M24 7v13M31 11v5"/></svg>이룸스튜디오 ';
const wind = '<b class="wind">관악기 입주 가능</b>';
const disc =
  '<svg class="disc" viewBox="0 0 300 300"><circle cx="150" cy="150" r="149" fill="#151617"/>' +
  Array.from(
    { length: 30 },
    (_, i) =>
      '<circle cx="150" cy="150" r="' +
      (53 + i * 3.25) +
      '" stroke="#bcad90" stroke-width=".65" fill="none"/>',
  ).join("") +
  '<circle cx="150" cy="150" r="51" fill="#e8bf87"/><circle cx="150" cy="150" r="6" fill="#171717"/></svg>';
const contact =
  "<aside><div>입주 문의 <b>010-9488-5093</b></div><div>카카오톡 <b>yhk5093</b></div></aside>";
const offer = ({ free, condition, duration, monthly, note, extra }) =>
  free
    ? '<div class="offer special"><div><span>' +
      condition +
      "</span><b>" +
      free +
      '</b></div></div><div class="semester special"><b><mark>' +
      duration +
      " " +
      monthly +
      "</mark></b><div>" +
      note +
      "</div></div>"
    : '<div class="offer"><div><span>6개월 계약</span><b>매월 3만 원 할인</b></div><div><span>12개월 계약</span><b>매월 5만 원 할인</b></div></div><div class="semester"><div><span>새학기 혜택</span>12개월 계약 시</div><b>3개월간 매월 <mark>' +
      extra +
      "만 원 추가 할인</mark></b></div>";
const icons = {
  sound: '<path d="M3 14h6l9-7v26l-9-7H3zM24 15l10 10m0-10L24 25"/>',
  ac: '<rect x="3" y="6" width="34" height="18" rx="4"/><path d="M8 24v-6h24v6M27 12h3M12 28q0 5-5 5m13-5v7m8-7q0 5 5 5"/>',
  heat: '<path d="M3 28h34v6H3zM10 22C4 16 16 13 10 6m10 16c-6-6 6-9 0-16m10 16c-6-6 6-9 0-16"/>',
  air: '<path d="M3 15h19a5 5 0 1 0-5-5M6 21h25a5 5 0 1 0-5-5M3 27h17a5 5 0 1 1-5 5"/>',
  wifi: '<path d="M3 14Q20 0 37 14M8 20q12-10 24 0M13 26q7-6 14 0"/><circle cx="20" cy="32" r="1.8" fill="currentColor"/>',
  lock: '<rect x="7" y="16" width="26" height="20" rx="4"/><path d="M12 16v-5a8 8 0 0 1 16 0v5M20 25v5"/><circle cx="20" cy="24" r="2"/>',
  shower:
    '<path d="M5 36V12a8 8 0 0 1 16 0v2M12 22a9 8 0 0 1 18 0M10 22h22m-17 5-1 2m7-2v2m6-2 1 2m-16 5-.5 1m9.5-1v1m9-1 .5 1"/>',
  oven: '<rect x="2" y="8" width="36" height="24" rx="4"/><path d="M27 8v24M32 15h1m-1 6h1M7 27h15M10 22q-2-2 0-4t0-4m7 8q-2-2 0-4t0-4"/>',
  water: '<path d="M8 5h24l-3 30H11zM10 19q5-4 10 0t10 0"/>',
  cam: '<path d="M3 6h32l-6 14H8zM31 16l5 2-3 7-5-3M17 20v6l-6 6H4M4 27v10"/>',
  people:
    '<circle cx="15" cy="12" r="6"/><path d="M3 34a12 11 0 0 1 24 0M26 7a6 6 0 0 1 0 11m2 6q8 1 9 10"/>',
};
const icon = (id) =>
  '<svg viewBox="0 0 40 40" fill="none" stroke="currentColor" stroke-width="2.25" stroke-linecap="round" stroke-linejoin="round">' +
  icons[id] +
  "</svg>";
const grid = (items) =>
  '<div class="features">' +
  items.map(([id, label]) => "<div>" + icon(id) + label + "</div>").join("") +
  "</div>";
const branches = [
  [10, "mokdong", "목동점", "5호선 목동역 도보 1분"],
  [9, "samsung", "삼성점", "9호선 삼성중앙역 도보 4분"],
  [11, "hongdae", "홍대점", "2호선 홍대입구역 도보 6분"],
  [14, "incheon", "인천점", "간석오거리역 도보 5분"],
  [13, "bongcheon", "봉천 1호점", "2호선 봉천역 도보 1분"],
  [43, "bongcheon2", "봉천 2호점", "관악구 봉천로 407"],
];

const escape = (s) =>
  String(s)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
function render(branch, info, images, date, design = 0) {
  const promo = require("./discount.cjs")(branch[0]);
  const theme = require("./titles.cjs").designs[design];
  if (theme === undefined) throw Error("디자인 순번 확인 필요");
  const [id, key, name, station] = branch;
  const all = Object.values(info.rooms_by_floor).flat().filter(available);
  if (!all.length) return null;
  const outdoor = fs
    .readFileSync(path.join(__dirname, "assets", key + ".jpg"))
    .toString("base64");
  const table = all
    .map(
      (
        r,
      ) => `<section><div><strong>${escape(r.name)}</strong><small>${escape(r.floor)}　${r.area > 0 ? r.area + "㎡" : "면적 문의"}</small></div>
 <div class="price">${r.price > 0 ? "월 <strong>" + r.price / 10000 + "</strong>만 원" : "가격 문의"}</div></section>`,
    )
    .join("");
  const deposits = new Set(all.map((r) => r.deposit));
  const deposit =
    deposits.size === 1 && all[0].deposit > 0
      ? all[0].deposit / 10000 + "만 원"
      : "문의";
  let html = `<!doctype html><html lang="ko"><meta charset="utf-8"><style>@font-face{font-family:P;src:url(data:font/woff2;base64,${font});font-weight:100 900}${style}</style>
 <body class="B ${theme ? "alt " + theme : ""} ${id === 10 ? "mok" : ""} ${all.length > 1 ? "multi" : ""}">
 <header><b>${logo + name}</b><span>${station}</span></header>
 <div class="intro">${design ? require("./art.cjs")(theme, outdoor, promo) : disc}<h1>공실 안내</h1>${id === 10 ? wind : ""}</div>
 <main><div class="label">입주 가능한 방 ${all.length}개</div><div class="rooms">${table}</div>
 <div class="dep">보증금 ${deposit}<span>${date} 기준</span></div>${offer(promo)}</main>${contact}`;
  for (const f of new Set(all.map((r) => r.floor)))
    html += planFor(id, f, info.rooms_by_floor[f]);
  for (const r of all) {
    const photos = r.images
      .slice(0, 2)
      .map((i) => images.get(i.url))
      .filter(Boolean);
    if (!photos.length) continue;
    html +=
      '<h3 class="roomphotos">' +
      escape(r.name) +
      " 내부<span>" +
      escape(r.floor) +
      (r.area > 0 ? " · " + r.area + "㎡" : "") +
      '</span></h3><div class="gallery">' +
      photos
        .map((p) => '<img src="data:image/jpeg;base64,' + p + '">')
        .join("") +
      "</div>";
  }
  if (theme !== "forest")
    html += '<img class="out" src="data:image/jpeg;base64,' + outdoor + '">';
  const equip = [
    ["sound", "이중 방음·이중문"],
    ["ac", "개별 에어컨"],
    ["heat", "바닥 난방"],
    ["air", "상시 환기"],
    ["wifi", "와이파이·유선 랜"],
    ["lock", "개별 도어락"],
  ];
  const common = [
    ["shower", "24시간<br>온수 샤워"],
    ["oven", "전자레인지"],
    ["water", "식수"],
    ["cam", "24시간<br>복도 CCTV"],
  ];
  const set = {
    10: [0, 1, 2, 3, 4, 5],
    9: [0, 3, 5],
    11: [0, 1, 2, 4, 5],
    13: [0, 1, 2, 4, 5],
    14: [0, 4, 5],
    43: [0, 5],
  }[id];
  const amenities =
    id === 9
      ? [common[0], common[3]]
      : id === 43
        ? [["shower", "샤워실"], common[3]]
        : common;
  return (
    html +
    '<div class="services"><article><h3>개인 연습실</h3>' +
    grid(set.map((i) => equip[i])) +
    '</article><div class="second"><h3>공용시설</h3>' +
    grid(amenities) +
    '<div class="extra">' +
    icon("people") +
    "개인 레슨·동반 작업 추가 요금 없음</div></div></div><footer><h3>오시는 길</h3><p>" +
    escape(info.address) +
    "</p>" +
    (id === 43 ? "" : "<p>" + station + "</p>") +
    "</footer>" +
    contact
  );
}

module.exports = { render, branches };
