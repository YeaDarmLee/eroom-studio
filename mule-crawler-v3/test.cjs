const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs"),
  os = require("node:os"),
  path = require("node:path");
const { refresh } = require("./index.cjs");
const { branches, render } = require("./template.cjs");
const { planFor } = require("./plans.cjs");
const range = (a, b) => Array.from({ length: b - a + 1 }, (_, i) => i + a);
const mock = {
  9: [[3, range(1, 19)]],
  10: [
    [3, range(301, 317)],
    [4, range(401, 404)],
    ["지하1", ["B01", "B02"]],
  ],
  11: [
    [3, range(300, 310)],
    [4, range(401, 410)],
  ],
  13: [
    [2, range(1, 8)],
    [3, range(9, 16)],
  ],
  14: [[4, range(1, 9)]],
  43: [[2, range(1, 12)]],
};
function model([id, , name]) {
  const rooms_by_floor = {};
  for (const [f, ns] of mock[id]) {
    const floor = f + "층";
    rooms_by_floor[floor] = ns.map((n) => ({
      floor,
      name: n + "호",
      room_type: "monthly",
      status: "occupied",
      price: 500000,
      area: 8,
      deposit: 300000,
      images: [],
    }));
  }
  return {
    id,
    name: { 13: "봉천점", 43: "봉천점 2" }[id] || name,
    address: "예시",
    rooms_by_floor,
  };
}
for (const branch of branches)
  test(branch[2] + " 각 호실로 공실 이동", () => {
    const data = model(branch);
    for (const [floor, rooms] of Object.entries(data.rooms_by_floor)) {
      for (const r of rooms) {
        r.status = "available";
        const svg = planFor(branch[0], floor, rooms);
        assert.equal((svg.match(/data-route=/g) || []).length, 1);
        assert.ok(svg.includes('data-route="' + r.name.slice(0, -1) + '"'));
        assert.equal((svg.match(/>공실<\/text>/g) || []).length, 1);
        assert.doesNotMatch(svg, /NaN|undefined/);
        r.status = "occupied";
      }
    }
    for (const r of Object.values(data.rooms_by_floor).flat())
      r.status = "available";
    const html = render(branch, data, new Map(), "TEST");
    assert.equal(html.includes("관악기"), data.id === 10);
    const freeMonth = [9, 10, 13, 43].includes(data.id);
    for (let i = 0; i < 5; i++) {
      const page = render(branch, data, new Map(), "TEST", i);
      if (freeMonth) {
        const body = page.split("<body")[1];
        assert.ok(
          body.includes("6개월 이상 계약 시") &&
            body.includes("12개월 계약 시에도 월 할인은 6개월만 적용"),
        );
        assert.equal(body.split("첫 달 무료").length, i === 2 ? 3 : 2);
        assert.equal(
          body.split("6개월간 월 10만 원 할인").length,
          i === 2 ? 3 : 2,
        );
        assert.ok(
          !/새학기|계약 기간 내내|추가 할인|75만원|매월 3만/.test(body),
        );
      } else {
        assert.ok(page.includes("<mark>1만 원 추가 할인</mark>"));
        if (i === 2) assert.ok(page.includes("<b>63<span>만 원 할인"));
      }
    }
    if (data.id === 43) assert.ok(!html.includes("바닥 난방"));
  });
test("미리보기는 공실 변동 없이도 다음 게시 디자인을 따라가며 순번을 유지한다", async (t) => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "eroom-preview-"));
  const state = path.join(dir, "live-titles");
  const file = path.join(state, "mokdong.json");
  fs.mkdirSync(state);
  t.after(() => {
    fs.rmSync(file, { force: true });
    fs.rmSync(path.join(dir, "promo_mokdong.jpg"), { force: true });
    fs.rmdirSync(state);
    fs.rmdirSync(dir);
  });
  const branch = branches[0],
    data = model(branch);
  data.rooms_by_floor["3층"][0].status = "available";
  const memo = new Map();
  let output;
  const run = () =>
    refresh(branch, {
      dir,
      memo,
      read: async () => data,
      load: async () => "photo",
      draw: async (html) => {
        output = html;
        return "jpeg";
      },
    });
  await run();
  assert.ok(output.includes('class="disc"'));
  assert.ok(!fs.existsSync(file));
  for (const [next, theme] of [
    [1, "wave"],
    [2, "ticket"],
    [3, "forest"],
    [4, "tape"],
    [0, ""],
  ]) {
    const value = JSON.stringify({ next });
    fs.writeFileSync(file, value);
    await run();
    assert.ok(
      output.includes(theme ? 'class="B alt ' + theme : 'class="disc"'),
    );
    assert.equal(await run(), "변경 없음");
    assert.equal(fs.readFileSync(file, "utf8"), value);
  }
});
test("공실·사진·가격 변경, 조회 실패, 만실", async (t) => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "eroom-v3-"));
  const file = path.join(dir, "promo_mokdong.jpg");
  t.after(() => {
    fs.rmSync(file, { force: true });
    fs.rmdirSync(dir);
  });
  const branch = branches[0],
    d = model(branch);
  const [a, b, c] = d.rooms_by_floor["3층"];
  const memo = new Map();
  let output;
  const options = {
    dir,
    memo,
    read: async () => d,
    load: async (url) => url,
    draw: async (html) => {
      output = html;
      return "jpeg";
    },
  };
  const run = () => refresh(branch, options);
  a.status = "available";
  a.images = [{ url: "photoA" }];
  c.status = "available";
  c.room_type = "time_based";
  await run();
  assert.match(output, /data-route="301"/);
  assert.doesNotMatch(output, /data-route="303"/);
  assert.match(output, /base64,photoA"/);
  assert.equal(await run(), "변경 없음");
  a.status = "occupied";
  b.status = "available";
  b.images = [{ url: "photoB" }];
  await run();
  assert.doesNotMatch(output, /data-route="301"|base64,photoA"/);
  assert.match(output, /data-route="302"/);
  assert.match(output, /base64,photoB"/);
  b.images = [{ url: "photoC" }];
  await run();
  assert.match(output, /base64,photoC"/);
  b.price = 620000;
  await run();
  assert.match(output, />62<\/strong>/);
  b.images = [];
  await run();
  assert.doesNotMatch(output, /class="roomphotos"/);
  b.status = "occupied";
  assert.equal(await run(), "만실");
  assert.ok(!fs.existsSync(file));
  a.status = "available";
  b.status = "available";
  await run();
  assert.ok(fs.existsSync(file));
  assert.equal((output.match(/data-route=/g) || []).length, 2);
  options.read = async () => {
    throw Error("offline");
  };
  await assert.rejects(run, /offline/);
  assert.ok(!fs.existsSync(file));
});
