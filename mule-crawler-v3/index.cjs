const fs = require("node:fs");
const path = require("node:path");
const { setTimeout: delay } = require("node:timers/promises");
const { chromium } = require("playwright");
const sharp = require("sharp");
const { branches, render } = require("./template.cjs");
const { nextIndex } = require("./titles.cjs");
const { available, layouts } = require("./plans.cjs");
const origin = "https://eroom-studio.co.kr";
const output = path.join(__dirname, "result");
const names = { 13: "봉천점", 43: "봉천점 2" };
async function get(url) {
  for (let attempt = 0; ; attempt++) {
    try {
      const response = await fetch(origin + url, {
        signal: AbortSignal.timeout(20000),
        redirect: "error",
        cache: "no-store",
      });
      if (!response.ok) throw Error("HTTP " + response.status);
      return Buffer.from(await response.arrayBuffer());
    } catch (e) {
      if (attempt) throw Error(url + " " + (e.cause?.message || e.message));
      await delay(700);
    }
  }
}
async function snapshot(id) {
  return JSON.parse(await get("/api/public/branches/" + id));
}
function check(branch, info) {
  const [id, , name] = branch;
  if (
    info.id !== id ||
    info.name !== (names[id] || name) ||
    !info.rooms_by_floor
  )
    throw Error("지점 불일치");
  const floors = info.rooms_by_floor;
  if (!layouts[id].every((f) => floors[f]?.length))
    throw Error("층 데이터 누락");
  for (const [floor, rooms] of Object.entries(floors)) {
    if (!Array.isArray(rooms) || !layouts[id].includes(floor))
      throw Error("층 구성 변경");
    for (const r of rooms) {
      if (
        r.floor !== floor ||
        !r.name ||
        !r.status ||
        !r.room_type ||
        !Array.isArray(r.images)
      )
        throw Error("호실 정보 오류");
      for (const key of ["price", "area", "deposit"])
        if (r[key] != null && !Number.isFinite(r[key]))
          throw Error("금액 또는 면적 오류");
    }
    rooms.sort((a, b) => a.name.localeCompare(b.name, "ko", { numeric: true }));
  }
  return Object.values(floors).flat().filter(available);
}
async function photo(url) {
  if (
    typeof url !== "string" ||
    !/^\/static\/uploads\/rooms\/[^/\\?#]+$/u.test(url)
  )
    throw Error("잘못된 사진 경로");
  const bytes = await get(url);
  return sharp(bytes)
    .rotate()
    .resize({
      width: 1050,
      height: 1400,
      fit: "inside",
      withoutEnlargement: true,
    })
    .jpeg({ quality: 91 })
    .toBuffer()
    .then((b) => b.toString("base64"));
}
function today() {
  return new Intl.DateTimeFormat("sv-SE", { timeZone: "Asia/Seoul" }).format(
    new Date(),
  );
}
async function screenshot(browser, html, n) {
  const page = await browser.newPage({
    viewport: { width: 600, height: 800 },
    deviceScaleFactor: 2,
  });
  try {
    await page.setContent(html);
    const result = await page.evaluate(async () => {
      await document.fonts.ready;
      await Promise.all([...document.images].map((i) => i.decode()));
      return [
        document.body.scrollWidth,
        document.querySelectorAll("[data-route]").length,
        document.body.scrollHeight,
      ];
    });
    if (result[0] !== 600 || result[1] !== n || result[2] > 16000)
      throw Error("렌더링 검증 실패 " + result);
    return await page.screenshot({ quality: 94, type: "jpeg", fullPage: true });
  } finally {
    await page.close();
  }
}
async function collectPhotos(rooms, key, load = photo) {
  const photos = new Map();
  let missing = 0;
  for (const room of rooms) {
    for (const item of room.images.slice(0, 2)) {
      try {
        photos.set(item.url, await load(item.url));
      } catch (e) {
        missing++;
        console.warn(key, room.name, e.message);
      }
    }
  }
  return { photos, missing };
}
function signature(info, date) {
  return JSON.stringify([
    date,
    info.address,
    Object.values(info.rooms_by_floor)
      .flat()
      .map((r) => [
        r.floor,
        r.name,
        r.room_type,
        r.status,
        ...(available(r) ? [r.area, r.price, r.deposit, r.images] : []),
      ]),
  ]);
}
// 매번 한 지점의 동일한 응답으로 목록, 도면, 사진을 구성한다.
async function refresh(
  branch,
  { dir = output, read = snapshot, load = photo, draw, memo, date = today() },
) {
  const [id, key] = branch;
  const file = path.join(dir, "promo_" + key + ".jpg"),
    pending = file + "." + process.pid + ".tmp";
  const clear = () => {
    memo.delete(key);
    fs.rmSync(file, { force: true });
  };
  try {
    const info = await read(id),
      rooms = check(branch, info);
    if (!rooms.length) {
      clear();
      return "만실";
    }
    const design = nextIndex(path.join(dir, "live-titles"), key);
    const sig = design + ":" + signature(info, date);
    if (memo.get(key) === sig && fs.existsSync(file)) return "변경 없음";
    clear();
    const { photos, missing } = await collectPhotos(rooms, key, load);
    const html = render(branch, info, photos, date, design);
    const jpeg = await draw(html, rooms.length);
    fs.writeFileSync(pending, jpeg);
    fs.renameSync(pending, file);
    if (!missing) memo.set(key, sig);
    return (
      rooms.map((r) => r.name).join(", ") +
      " / 사진 " +
      photos.size +
      "장" +
      (missing ? " / 실패 " + missing + "장 재시도 예정" : "")
    );
  } catch (e) {
    clear();
    throw e;
  } finally {
    fs.rmSync(pending, { force: true });
  }
}
// Windows 실행 파일과 CLI가 같은 출력 디렉터리에 중복 실행되지 않도록 한다.
function lock(dir) {
  const file = path.join(dir, "running.pid");
  if (fs.existsSync(file)) {
    const pid = Number(fs.readFileSync(file, "utf8"));
    if (Number.isInteger(pid) && pid > 0) {
      try {
        process.kill(pid, 0);
        throw Error("V3 이미 실행 중 (PID " + pid + ")");
      } catch (e) {
        if (e.code !== "ESRCH") throw e;
      }
    }
    fs.unlinkSync(file);
  }
  fs.writeFileSync(file, String(process.pid), { flag: "wx" });
  return () => fs.rmSync(file, { force: true });
}
async function main() {
  const args = process.argv.slice(2),
    watch = args.includes("--watch"),
    keys = args.filter((a) => a !== "--watch");
  if (keys.some((key) => !branches.some((b) => b[1] === key)))
    throw Error("지원 지점: " + branches.map((b) => b[1]).join(", "));
  const targets = branches.filter((b) => !keys.length || keys.includes(b[1]));
  fs.mkdirSync(output, { recursive: true });
  const unlock = lock(output);
  const stop = path.join(output, "stop.request");
  fs.rmSync(stop, { force: true });
  const memo = new Map();
  let browser;
  async function draw(html, n) {
    if (!browser?.isConnected())
      browser = await chromium.launch({ channel: "chrome" });
    return screenshot(browser, html, n);
  }
  try {
    do {
      let failed = false;
      for (const branch of targets) {
        if (watch && fs.existsSync(stop)) return;
        try {
          console.log(
            new Date().toLocaleString("ko-KR"),
            branch[2],
            await refresh(branch, { memo, draw }),
          );
        } catch (e) {
          failed = true;
          console.error(branch[2], e.message);
        }
      }
      if (!watch) {
        if (failed) process.exitCode = 1;
        break;
      }
      await browser?.close();
      browser = null;
      const next = Date.now() + 300000;
      while (Date.now() < next) {
        if (fs.existsSync(stop)) return;
        await delay(1000);
      }
    } while (watch);
  } finally {
    unlock();
    await browser?.close();
  }
}
if (require.main === module)
  main().catch((e) => {
    console.error(e);
    process.exitCode = 1;
  });
module.exports = {
  collectPhotos,
  check,
  refresh,
  screenshot,
  snapshot,
  today,
  signature,
};
