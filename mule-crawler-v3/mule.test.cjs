const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { chromium } = require("playwright");
const { branches } = require("./template.cjs");
const { postText, target } = require("./mule.cjs");
const { settingsFor, login } = require("./publish.cjs");
const { simulate } = require("./dry-run.cjs");

test("실게시 이중 잠금 및 설정 누락과 게시글 중복 차단", () => {
  assert.throws(() => settingsFor(["mokdong", "--publish"], {}), /잠금/);
  assert.throws(
    () => settingsFor(["mokdong"], { MULE_V3_CONFIRM: "mokdong" }),
    /잠금/,
  );
  assert.throws(
    () => settingsFor(["mokdong", "--publish"], { MULE_V3_CONFIRM: "samsung" }),
    /잠금/,
  );
  assert.throws(
    () => target(branches[5], { MULE_POST_IDX_BONGCHEON: "12" }),
    /미설정/,
  );
  assert.throws(
    () =>
      target(branches[0], {
        MULE_POST_IDX_MOKDONG: "12",
        MULE_POST_IDX_INCHEON: "12",
      }),
    /중복/,
  );
});
test("봉천 2호점 콘텐츠와 부천 게시 계정 연결, 1호점과 중복 차단", () => {
  const second = branches.find((b) => b[1] === "bongcheon2");
  const first = branches.find((b) => b[1] === "bongcheon");
  const env = { MULE_POST_IDX_BONGCHEON: "11", MULE_POST_IDX_BUCHEON: "22" };
  assert.equal(target(first, env), "11");
  assert.equal(target(second, env), "22");
  const draft = postText(second, [
    { name: "2호", floor: "2층", price: 520000, area: 6.6 },
  ]);
  assert.match(draft.title, /봉천 2호점/);
  assert.doesNotMatch(JSON.stringify(draft), /부천|관악기/);
  const duplicate = { ...env, MULE_POST_IDX_BUCHEON: "11" };
  for (const branch of [first, second])
    assert.throws(() => target(branch, duplicate), /중복/);
  assert.throws(
    () => settingsFor(["bucheon", "--publish"], { MULE_V3_CONFIRM: "bucheon" }),
    /잠금/,
  );
});
test("만실 생략 및 목동만 관악기 표시", () => {
  for (const branch of branches) {
    assert.equal(postText(branch, []), null);
    const draft = postText(branch, [
      { floor: "3층", name: "301호", price: 400000, area: 6 },
    ]);
    assert.equal(draft.title.includes("관악기"), branch[1] === "mokdong");
    assert.equal(
      draft.lines.join("").includes("관악기"),
      branch[1] === "mokdong",
    );
    assert.match(
      draft.lines.join(""),
      [9, 10, 13, 43].includes(branch[0])
        ? /6개월 이상 계약 시 첫 달 무료 \+ 6개월간 월 10만 원 할인12개월 계약 시에도 월 할인은 6개월만 적용/
        : /3개월간 매월 1만 원/,
    );
  }
});
test("네트워크 없는 로그인 화면과 Summernote 저장, 공실 변경 시 저장 중단", async () => {
  const browser = await chromium.launch({ channel: "chrome" });
  try {
    for (const mode of ["password", "kakao"]) {
      const ctx = await browser.newContext({
        offline: true,
        serviceWorkers: "block",
      });
      await ctx.route("**/*", (route) =>
        route.fulfill({
          contentType: "text/html; charset=utf-8",
          body: `
 <li class="l-login" onclick="document.querySelector('div').hidden=false">로그인</li>
 <div hidden><input id="login-user-id"><input id="login-user-pw" type="password">
 <a class="login-bt login" onclick="if(document.querySelector('#login-user-pw').value==='fake')document.querySelector('footer').hidden=false">로그인</a>
 <a class="login-bt" onclick="document.querySelector('footer').hidden=false">카카오로 로그인</a>
 </div><footer hidden><li class="l-logout">로그아웃</li></footer>`,
        }),
      );
      const page = await ctx.newPage();
      page.setDefaultTimeout(4000);
      await login(page, { mode, user: "test", pw: "fake" });
      await ctx.close();
    }
    const draft = {
      title: "공실 테스트",
      lines: ["3층 301호", "월 40만 원"],
      file: {
        name: "test.jpg",
        mimeType: "image/jpeg",
        buffer: fs.readFileSync(path.join(__dirname, "assets", "mokdong.jpg")),
      },
    };
    await simulate(browser, branches[0], draft);
    const events = [];
    await assert.rejects(
      simulate(browser, branches[0], draft, {
        events,
        verify: async () => {
          throw Error("공실 변경");
        },
      }),
      /공실 변경/,
    );
    assert.deepEqual(events, ["image"]);
  } finally {
    await browser.close();
  }
});

const { titlesFor, rotate } = require("./titles.cjs");
test("6개 지점 30개 제목, 할인·수량·가격과 사진 정보 갱신", () => {
  const unique = new Set();
  for (const b of branches) {
    const room = { price: 550000, area: 8.16, images: [{ url: "pic" }] };
    const titles = titlesFor(b, [{ price: 450000, images: [] }, room]);
    assert.equal(titles.length, 5);
    for (const title of titles) {
      unique.add(title);
      assert.ok(
        title.includes(
          [9, 10, 13, 43].includes(b[0])
            ? "[6개월 이상 계약 시 첫 달 무료 + 6개월간 월 10만원 할인]"
            : "[새학기 12개월 계약 시 총 63만원 할인]",
        ),
      );
      assert.match(title, /공실 2개/);
      assert.match(title, /월 45만원부터/);
      assert.doesNotMatch(title, /사진/);
      assert.equal(title.includes("관악기"), b[1] === "mokdong");
    }
    for (const title of titlesFor(b, [room])) {
      assert.match(title, /공실 1개/);
      assert.match(title, /월 55만원/);
      assert.doesNotMatch(title, /부터|45만원/);
    }
    for (const title of titlesFor(b, [{ price: 0 }]))
      assert.match(title, /월 이용료 문의/);
    assert.deepEqual(titlesFor(b, []), []);
  }
  assert.equal(unique.size, 30);
});
test("5번 후 1번 복귀, 실패·만실 시 유지, 실게시와 모의 및 지점별 순번 분리", async (t) => {
  const tmp = fs.mkdtempSync(
    path.join(require("node:os").tmpdir(), "eroom-rotation-"),
  );
  const draft = { titles: ["a", "b", "c", "d", "e"] };
  draft.fileFor = async (index) => "design-" + index;
  const save = async (d) => {
    assert.equal(d.file, "design-" + draft.titles.indexOf(d.title));
    return d.title;
  };
  const mock = path.join(tmp, "mock"),
    live = path.join(tmp, "live");
  t.after(() => {
    for (const [dir, keys] of [
      [mock, ["mokdong", "samsung"]],
      [live, ["mokdong"]],
    ]) {
      for (const key of keys)
        fs.rmSync(path.join(dir, key + ".json"), { force: true });
      fs.rmdirSync(dir);
    }
    fs.rmdirSync(tmp);
  });
  for (const expected of "abcdea")
    assert.equal(await rotate(mock, "mokdong", draft, save), expected);
  await assert.rejects(
    rotate(mock, "mokdong", draft, async () => {
      throw Error("실패");
    }),
    /실패/,
  );
  await rotate(mock, "mokdong", null, save);
  assert.equal(await rotate(mock, "mokdong", draft, save), "b");
  assert.equal(await rotate(mock, "samsung", draft, save), "a");
  assert.equal(await rotate(live, "mokdong", draft, save), "a");
});
