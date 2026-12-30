// 뮬 네트워크 및 로그인 설정 없이 실제 Summernote를 로컬에서 구동한다.
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const { chromium } = require("playwright");
const { prepare, edit, detail } = require("./mule.cjs");
const { branches } = require("./template.cjs");
const { rotate } = require("./titles.cjs");
const origin = "https://mule-test.invalid";
const library = (file) =>
  fs.readFileSync(path.join(__dirname, "node_modules", file), "utf8");
const fixture = `<!doctype html><meta charset="utf-8">
<style>${library("summernote/dist/summernote-lite.css").replace(/@font-face\s*\{[^}]*\}/g, "")}</style>
<input id="input-title" value="이전 제목"><div id="summernote">이전 글</div><a id="bt-save" href="#">저장</a>
<script>${library("jquery/dist/jquery.min.js")}</script>
<script>${library("summernote/dist/summernote-lite.min.js")}</script>
<script>
$('#summernote').summernote({height:400,toolbar:[['insert',['picture']]],callbacks:{
 async onImageUpload(files){
 const result=await fetch('/image',{method:'POST',body:files[0]})
 if(result.ok)$('#summernote').summernote('insertImage',await result.text())
 }
}})
document.querySelector('#bt-save').onclick=async e=>{
 e.preventDefault()
 const res=await fetch('/save',{method:'POST',body:JSON.stringify({idx:new URL(location).searchParams.get('idx'),title:$('#input-title').val(),html:$('#summernote').summernote('code')})})
 if(res.ok)location.href=await res.text()
}
</script>`;

async function simulate(
  browser,
  branch,
  draft,
  { verify = async () => {}, events = [] } = {},
) {
  const context = await browser.newContext({
    serviceWorkers: "block",
    offline: true,
  });
  const idx = String(branch[0]),
    view = detail(origin, idx),
    form = view.replace("v=v", "v=m");
  const asset = origin + "/" + draft.file.name;
  const unexpected = [];
  let saved;
  try {
    await context.route("**/*", async (route) => {
      const r = route.request(),
        url = r.url();
      if (url === view && r.method() === "GET")
        return route.fulfill({
          contentType: "text/html; charset=utf-8",
          body: saved
            ? "<h1>" + saved.title + "</h1>" + saved.html
            : '<a id="bt-modify" href="' + form + '">수정</a>',
        });
      if (url === form && r.method() === "GET")
        return route.fulfill({
          contentType: "text/html; charset=utf-8",
          body: fixture,
        });
      if (
        url === origin + "/image" &&
        r.method() === "POST" &&
        r.postDataBuffer()?.equals(draft.file.buffer)
      ) {
        events.push("image");
        return route.fulfill({ body: asset });
      }
      if (url === asset && r.method() === "GET")
        return route.fulfill({
          contentType: "image/jpeg",
          body: draft.file.buffer,
        });
      if (url === origin + "/save" && r.method() === "POST") {
        events.push("save");
        saved = JSON.parse(r.postData());
        return route.fulfill({ body: view });
      }
      unexpected.push(url);
      return route.abort();
    });
    const page = await context.newPage();
    page.setDefaultTimeout(8000);
    await edit(page, origin, idx, draft, verify);
    assert.deepEqual(unexpected, []);
    assert.deepEqual(events, ["image", "save"]);
    assert.equal(saved.idx, idx);
    assert.equal(saved.title, draft.title);
    assert.ok(!saved.html.includes("이전 글"));
    assert.equal(await page.locator("img").count(), 1);
    assert.equal(await page.locator("img").getAttribute("src"), asset);
    const body = await page.locator("body").innerText();
    for (const line of draft.lines) assert.ok(body.includes(line));
    return saved;
  } finally {
    await context.close();
  }
}
async function run() {
  const args = process.argv.slice(2);
  const all = args.includes("--all-titles");
  const keys = args.filter((a) => a !== "--all-titles");
  const report = [
    "# 뮬 지점별 제목 5종",
    "",
    "모의 게시 결과입니다. 월 요금은 할인 전 공실 기준이며, 실제 게시 시 최신 정보로 다시 계산합니다.",
    "",
  ];
  if (keys.some((key) => !branches.some((b) => b[1] === key)))
    throw Error("테스트할 지점 키만 입력하세요.");
  const browser = await chromium.launch({ channel: "chrome" });
  const dest = path.join(__dirname, "result", "dry-run");
  fs.mkdirSync(dest, { recursive: true });
  let failed = false;
  const cards = [];
  try {
    for (const branch of branches) {
      const [, key, name] = branch;
      if (keys.length && !keys.includes(key)) continue;
      const file = path.join(dest, key + ".html");
      fs.rmSync(file, { force: true });
      try {
        const draft = await prepare(browser, branch);
        if (!draft) {
          console.log(name, "만실 생략");
          continue;
        }
        const rotation = path.join(dest, "rotation");
        let saved;
        for (let n = 0; n < (all ? draft.titles.length : 1); n++) {
          const result = await rotate(
            rotation,
            key,
            draft,
            async (selected) => {
              const result = await simulate(browser, branch, selected);
              if (all && !keys.length) {
                const number = selected.designIndex + 1,
                  src = key + "-" + number + ".jpg";
                fs.writeFileSync(path.join(dest, src), selected.file.buffer);
                cards.push({ key, name, number, src, title: selected.title });
              }
              return { ...result, file: selected.file };
            },
          );
          saved ??= result;
          console.log("모의 저장 확인", result.title);
        }
        if (all)
          report.push(
            "## " + name,
            "",
            ...draft.titles.map((t, i) => i + 1 + ". " + t),
            "",
          );
        const preview =
          '<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>body{margin:28px auto;padding:0 14px;max-width:650px;font:16px/1.6 Malgun Gothic,sans-serif;word-break:keep-all}h1{font-size:24px}img{max-width:100%!important;height:auto}b{color:#87562b}</style><b>V3 모의 게시 · 미발행</b><h1>' +
          saved.title +
          "</h1>" +
          saved.html.replace(
            origin + "/" + saved.file.name,
            "data:image/jpeg;base64," + saved.file.buffer.toString("base64"),
          );
        fs.writeFileSync(file, preview);
      } catch (e) {
        failed = true;
        console.error(name, e.message);
      }
    }
  } finally {
    await browser.close();
  }
  if (failed) process.exitCode = 1;
  else if (all && !keys.length) {
    fs.writeFileSync(path.join(dest, "cards.json"), JSON.stringify(cards));
    fs.writeFileSync(path.join(dest, "titles.md"), report.join("\n"));
  }
}
if (require.main === module)
  run().catch((e) => {
    console.error(e);
    process.exitCode = 1;
  });
module.exports = { simulate };
