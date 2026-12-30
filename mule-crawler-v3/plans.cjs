const gold = "#f5c78b";
const textAt = (x, y, label, size = 25, color = "#fffaf0", weight = 600) =>
  `<text x="${x}" y="${y}" fill="${color}" font-size="${size}" font-weight="${weight}" text-anchor="middle" dominant-baseline="central">${label}</text>`;

const layouts = {
  9: ["3층"],
  10: ["3층", "4층", "지하1층"],
  11: ["3층", "4층"],
  13: ["2층", "3층"],
  14: ["4층"],
  43: ["2층"],
};
const available = (r) => r.room_type === "monthly" && r.status === "available";

// 문 앞까지의 복도 중심선을 층별로 연결한다. 좌표는 SVG 배치도 기준.
function route(id, f, n, x, y) {
  if (id === 10) {
    if (f === "4층") return "M143 48 H189 V" + y + " H" + x;
    if (f === "지하1층") return "M351 181 H252 V" + y;
    const aisle = n <= 308 ? 139 : 397;
    return "M253 351 V316 H" + aisle + " V" + y + " H" + x;
  }
  if (id === 11) return "M259 472 V" + y + " H" + x;
  if (id === 14)
    return n === 5
      ? "M167 483 H268 V80 H174"
      : "M167 483 H268 V" + y + " H" + x;
  if (id === 13) {
    const k = n > 8 ? n - 8 : n;
    return "M375 316 H321 V" + (k <= 4 ? 147 : 386) + " H" + x + " V" + y;
  }
  if (id === 43)
    return (
      "M49 287 H114 V" +
      ([1, 2, 12].includes(n) ? y : 132) +
      " H" +
      x +
      " V" +
      y
    );
  if (id === 9 && n === 5) return "M472 389 V419 H189 V65 H221";
  if (id === 9)
    return n === 19
      ? "M472 389 V608 H398 V618"
      : "M472 389 V419 H189 V" + y + " H" + x;
}
function planFor(id, f, rs) {
  if (!layouts[id]?.includes(f)) throw Error("미등록 도면 " + id + " " + f);
  let svg = "",
    h = 540,
    seen = [],
    lines = "";
  const path = (n, x, y) => {
    lines +=
      '<path data-route="' +
      n +
      '" d="' +
      route(id, f, n, x, y) +
      '" fill="none" stroke="' +
      gold +
      '" stroke-linecap="round" stroke-dasharray="2 8" stroke-width="3.5"/>';
  };
  const add = (num, x, y, w, height, door) => {
    const rm = rs.find((r) => r.name === num + "호");
    if (!rm) throw Error(id + " missing " + num);
    seen.push(num);
    const monthly = rm.room_type === "monthly",
      free = available(rm),
      cx = x + w / 2,
      cy = y + height / 2;
    const doorY = id === 43 && num === 2 ? 132 : cy;
    const [dx, dy, dw, dh] = {
      l: [x - 2, doorY - 9, 5, 18],
      r: [x + w - 3, doorY - 9, 5, 18],
      t: [cx - 9, y - 2, 18, 5],
      b: [cx - 9, y + height - 3, 18, 5],
    }[door];
    if (free)
      path(
        num,
        ...{
          l: [x - 8, cy],
          r: [x + w + 8, doorY],
          t: [cx, y - 7],
          b: [cx, y + 7 + height],
        }[door],
      );
    svg +=
      '<rect rx="7" x="' +
      x +
      '" y="' +
      y +
      '" width="' +
      w +
      '" height="' +
      height +
      '" fill="' +
      (free ? gold : monthly ? "#514f4e" : "#2a2928") +
      '" stroke="' +
      (monthly ? "none" : "#837e76") +
      '"/><rect rx="2" x="' +
      dx +
      '" y="' +
      dy +
      '" width="' +
      dw +
      '" height="' +
      dh +
      '" fill="' +
      (free ? "#fff3de" : "#aba69e") +
      '"/>';
    svg += textAt(
      cx,
      cy - (free || !monthly ? 11 : 0),
      num,
      free ? 29 : 24,
      free ? "#281e14" : "#fffaf0",
      free ? 820 : 620,
    );
    if (free || !monthly)
      svg += textAt(
        cx,
        cy + 15,
        free ? "공실" : rm.room_type === "manager" ? "관리" : "시간제",
        18,
        free ? "#281e14" : "#e6d9c5",
        680,
      );
  };
  const col = (ns, x, y, w, step, side) =>
    ns.forEach((n, i) => add(n, x, y + i * step, w, step - 5, side));
  const label = (x, y, t) => (svg += textAt(x, y, t, 21, gold, 650));
  if (id === 10) {
    if (f === "3층") {
      h = 452;
      const wing = (ns, x, w, ys, side) =>
        ns.forEach((n, i) => add(n, x, ys[i], w, ys[i + 1] - ys[i] - 5, side));
      wing([304, 303, 302, 301], 2, 105, [3, 94, 180, 268, 355], "r");
      wing([305, 306, 307, 308], 172, 94, [3, 74, 144, 214, 284], "l");
      wing([312, 311, 310, 309], 271, 94, [3, 74, 144, 214, 284], "r");
      wing(
        [313, 314, 315, 316, 317],
        430,
        104,
        [3, 90, 166, 242, 318, 452],
        "l",
      );
      label(253, 398, "↑ 출입구");
      svg += textAt(364, 400, "샤워실 · 화장실", 18, "#e4d9c9", 520);
    } else if (f === "4층") {
      h = 400;
      col([401, 402, 403, 404], 246, 3, 223, 98, "l");
      label(86, 48, "출입구 →");
    } else {
      h = 500;
      add("B01", 200, 3, 217, 133, "b");
      add("B02", 45, 358, 414, 136, "t");
      label(412, 181, "← 출입구");
    }
  } else if (id === 11) {
    let top = f === "3층",
      a = top ? 304 : 405,
      b = top ? 305 : 406;
    col([a, a - 1, a - 2, a - 3], 52, 47, 156, 86, "r");
    add(a - 4, 52, 391, 93, 74, "r");
    col(
      Array.from({ length: top ? 6 : 5 }, (_, i) => b + i),
      315,
      3,
      158,
      81,
      "l",
    );
    label(259, 509, "↑ 출입구");
  } else if (id === 14) {
    add(5, 49, 3, 250, 70, "b");
    col([4, 3, 2, 1], 49, 90, 173, 96, "r");
    col([6, 7, 8, 9], 314, 90, 147, 86, "l");
    label(167, 513, "↑ 출입구");
  } else if (id === 13) {
    const s = f === "2층" ? 0 : 8;
    [
      [1, 362, 4, 145, 167, "l"],
      [2, 211, 4, 145, 113, "b"],
      [3, 18, 4, 187, 113, "b"],
      [4, 18, 123, 126, 116, "r"],
      [5, 150, s ? 180 : 211, 134, s ? 176 : 145, "b"],
      [6, 18, 245, 126, 111, "b"],
      [7, 18, 417, 159, 109, "t"],
      [8, 183, 417, 173, 109, "t"],
    ].forEach(([n, ...a]) => add(n + s, ...a));
    label(435, 322, "← 출입구");
  } else if (id === 43) {
    h = 334;
    add(1, 3, 159, 87, 107, "r");
    add(2, 3, 4, 87, 149, "r");
    [3, 4, 5, 6, 7].forEach((n, i) => add(n, 96 + i * 88, 4, 82, 101, "b"));
    [12, 11, 10, 9, 8].forEach((n, i) =>
      add(n, 139 + i * 79, 159, 74, 107, i ? "t" : "l"),
    );
    label(49, 314, "↑ 출입구");
  } else if (id === 9) {
    h = 708;
    add(6, 3, 3, 150, 119, "r");
    add(5, 158, 3, 126, 55, "b");
    col([7, 8, 9, 10, 11, 12, 13], 3, 127, 150, 82, "r");
    col([4, 3, 2, 1], 224, 73, 190, 78, "l");
    col([16, 15, 14], 224, 454, 91, 82, "l");
    col([17, 18], 320, 454, 94, 76, "r");
    add(19, 320, 618, 156, 77, "t");
    label(473, 366, "↓ 출입구");
  }
  if (seen.length !== rs.length) throw Error("floor mismatch");
  return (
    '<div class="plan"><h3>' +
    f +
    ' 배치도<span class="key"><i></i>공실<i></i>사용 중</span></h3><svg viewBox="0 0 536 ' +
    h +
    '">' +
    svg +
    lines +
    "</svg></div>"
  );
}

module.exports = { planFor, available, layouts };
