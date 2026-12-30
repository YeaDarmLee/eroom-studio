const {
  check,
  collectPhotos,
  screenshot,
  snapshot,
  signature,
  today,
} = require("./index.cjs");
const { branches, render } = require("./template.cjs");
const { titlesFor } = require("./titles.cjs");

function postText(branch, rooms) {
  const [id, , name, station] = branch;
  if (!rooms.length) return null;
  const price = (r) => (r.price > 0 ? r.price / 10000 + "만 원" : "문의");
  const titles = titlesFor(branch, rooms);
  const lines = [
    name + " · " + station,
    ...rooms.map(
      (r) =>
        r.floor +
        " " +
        r.name +
        " | " +
        (r.area > 0 ? r.area + "㎡" : "면적 문의") +
        " | 월 " +
        price(r),
    ),
  ];
  if (id === 10) lines.push("관악기 입주 가능");
  lines.push(...require("./discount.cjs")(id).lines);
  return { title: titles[0], titles, lines };
}

// 이미지와 텍스트를 같은 시점의 데이터에서 만들며 백그라운드 결과 파일은 건드리지 않는다.
async function prepare(browser, branch) {
  const info = await snapshot(branch[0]);
  const rooms = check(branch, info);
  if (!rooms.length) return null;
  const date = today();
  const { photos, missing } = await collectPhotos(rooms, branch[1]);
  if (missing) throw Error("일부 사진을 불러오지 못해 게시 중단");
  return {
    ...postText(branch, rooms),
    signature: signature(info, date),
    async fileFor(index) {
      return {
        name: "promo_" + branch[1] + ".jpg",
        mimeType: "image/jpeg",
        buffer: await screenshot(
          browser,
          render(branch, info, photos, date, index),
          rooms.length,
        ),
      };
    },
  };
}

async function verifyCurrent(branch, draft) {
  const info = await snapshot(branch[0]);
  check(branch, info);
  if (draft.signature !== signature(info, today()))
    throw Error("공실 정보 변경으로 저장 중단");
}

// 봉천 2호점은 기존 부천 게시글과 로그인 설정만 이어받는다.
function accountKey(branch) {
  return branch[1] === "bongcheon2" ? "BUCHEON" : branch[1].toUpperCase();
}

function target(branch, settings) {
  const idx = settings["MULE_POST_IDX_" + accountKey(branch)];
  if (!/^[1-9]\d*$/.test(idx || ""))
    throw Error(branch[2] + " 게시글 번호 미설정");
  if (
    branches.some(
      (b) =>
        b[1] !== branch[1] &&
        settings["MULE_POST_IDX_" + accountKey(b)] === idx,
    )
  )
    throw Error("지점 간 게시글 번호 중복");
  return idx;
}

function detail(origin, idx) {
  return origin + "/bbs/info/room?v=v&idx=" + idx;
}
function assertPost(page, origin, idx) {
  const u = new URL(page.url());
  if (
    u.origin !== origin ||
    u.pathname != "/bbs/info/room" ||
    u.searchParams.get("idx") !== idx
  )
    throw Error("대상 게시글 불일치");
}

async function edit(page, origin, idx, draft, verify) {
  if (!draft) return;
  await page.goto(detail(origin, idx), { waitUntil: "domcontentloaded" });
  assertPost(page, origin, idx);
  await page
    .locator("a#bt-modify:visible,a#bt-edit:visible,a#bt-update:visible")
    .click();
  const input = page.locator("input#input-title");
  await input.waitFor();
  assertPost(page, origin, idx);
  await input.fill(draft.title);
  await page.evaluate(() => window.$("#summernote").summernote("code", ""));
  await page.locator("i.note-icon-picture:visible").click();
  const file = page.locator("input.note-image-input[type=file]:visible");
  await file.setInputFiles(draft.file);
  const insert = page.locator(".note-image-btn:visible:enabled");
  if (await insert.count()) await insert.click();
  const image = page.locator(".note-editable img");
  await image.waitFor({ state: "attached" });
  await image.evaluate((img) => img.decode());
  const src = await image.evaluate((img) => img.src);
  if (!src.startsWith("https://")) throw Error("서버 이미지 등록 미확인");
  await page.evaluate((lines) => {
    const editor = window.$("#summernote");
    const paragraphs = lines.map((line) => {
      const p = document.createElement("p");
      p.textContent = line;
      return p.outerHTML;
    });
    editor.summernote("code", editor.summernote("code") + paragraphs.join(""));
  }, draft.lines);
  await image.evaluate((img) => img.decode());
  await verify();
  assertPost(page, origin, idx);
  const body = await page.locator(".note-editable").innerText();
  if (
    (await input.inputValue()) !== draft.title ||
    draft.lines.some((line) => !body.includes(line)) ||
    (await image.evaluate((img) => img.src)) !== src
  )
    throw Error("저장 전 내용 확인 실패");
  await page.locator("a#bt-save").click();
  await page.waitForURL(
    (u) =>
      u.origin === origin &&
      u.pathname === "/bbs/info/room" &&
      u.searchParams.get("idx") === idx &&
      u.searchParams.get("v") === "v",
    { waitUntil: "domcontentloaded" },
  );
  await page.getByText(draft.title, { exact: true }).first().waitFor();
}
module.exports = {
  prepare,
  verifyCurrent,
  edit,
  postText,
  detail,
  target,
  accountKey,
};
