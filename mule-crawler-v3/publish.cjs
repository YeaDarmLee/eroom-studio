// 실제 수정 전용 진입점. 이미지 감시기와 모의 실행은 이 파일을 불러오지 않는다.
const fs = require("node:fs");
const path = require("node:path");
const { parseEnv } = require("node:util");
const { chromium } = require("playwright");
const { branches } = require("./template.cjs");
const { rotate } = require("./titles.cjs");
const {
  target,
  prepare,
  verifyCurrent,
  edit,
  accountKey,
} = require("./mule.cjs");
const origin = "https://www.mule.co.kr";
function settingsFor(args, env) {
  const [key, flag] = args;
  const branch = branches.find((b) => b[1] === key);
  if (
    !branch ||
    args.length !== 2 ||
    flag !== "--publish" ||
    env.MULE_V3_CONFIRM !== key
  )
    throw Error("실제 게시 잠금 상태");
  const read = (file) =>
    fs.existsSync(file) ? parseEnv(fs.readFileSync(file, "utf8")) : {};
  const settings = {
    ...read(path.resolve(__dirname, "../mule-crawler-v2/.env")),
    ...read(path.join(__dirname, ".env")),
    ...env,
  };
  const idx = target(branch, settings);
  const upper = accountKey(branch);
  const mode =
    settings["MULE_LOGIN_MODE_" + upper] ||
    settings.MULE_LOGIN_MODE ||
    "password";
  const user = settings["MULE_ID_" + upper],
    pw = settings["MULE_PW_" + upper];
  if (
    !["password", "kakao"].includes(mode) ||
    (mode === "password" && (!user || !pw))
  )
    throw Error("로그인 설정 확인 필요");
  return { branch, idx, mode, user, pw };
}
async function login(page, config) {
  await page.goto(origin, { waitUntil: "domcontentloaded" });
  if (new URL(page.url()).origin !== origin)
    throw Error("뮬 로그인 주소 확인 실패");
  await page.locator("li.l-login").click();
  if (config.mode === "kakao") {
    await page
      .locator("a.login-bt", { hasText: "카카오로 로그인" })
      .first()
      .click();
    console.log("카카오 로그인 및 인증 대기 중");
  } else {
    await page.locator("#login-user-id").waitFor();
    if (new URL(page.url()).origin !== origin) throw Error("로그인 주소 변경");
    await page.locator("#login-user-id").fill(config.user);
    await page.locator("#login-user-pw").fill(config.pw);
    await page.locator("a.login-bt.login").click();
  }
  await page
    .locator("li.l-logout")
    .waitFor({ state: "visible", timeout: 120000 });
  if (new URL(page.url()).origin !== origin) throw Error("뮬 로그인 확인 실패");
}
async function publish(args, env) {
  const config = settingsFor(args, env);
  const { branch, idx } = config;
  const browser = await chromium.launch({ channel: "chrome", headless: false });
  try {
    const draft = await prepare(browser, branch);
    if (!draft) {
      console.log("만실로 게시 생략");
      return;
    }
    const page = await browser.newPage();
    await login(page, config);
    await verifyCurrent(branch, draft);
    await rotate(
      path.join(__dirname, "result", "live-titles"),
      branch[1],
      draft,
      async (selected) => {
        await verifyCurrent(branch, selected);
        await edit(page, origin, idx, selected, () =>
          verifyCurrent(branch, selected),
        );
      },
    );
    console.log(branch[2], "저장 후 제목 확인 완료");
  } finally {
    await browser.close();
  }
}
if (require.main === module)
  publish(process.argv.slice(2), process.env).catch((e) => {
    console.error(
      "게시 중단. 저장 후 오류일 수 있으므로 재실행 전 원문 확인 필요.",
      e.message.split("\n")[0],
    );
    process.exitCode = 1;
  });
module.exports = { settingsFor, login };
