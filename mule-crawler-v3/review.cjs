const fs = require("node:fs"),
  path = require("node:path"),
  sharp = require("sharp");
async function review() {
  const src = path.join(__dirname, "result/dry-run"),
    dest = path.resolve(__dirname, "../docs/mule-concepts/design-review");
  const cards = JSON.parse(
    fs.readFileSync(path.join(src, "cards.json"), "utf8"),
  ).sort((a, b) => a.number - b.number);
  fs.mkdirSync(dest, { recursive: true });
  const groups = new Map(cards.map((c) => [c.key, c.name]));
  const names = ["레코드", "블루 웨이브", "할인 티켓", "공간 사진", "카세트"];
  const escape = (s) =>
    s.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
  for (const c of cards) {
    const file = path.join(src, c.src);
    fs.copyFileSync(file, path.join(dest, c.src));
    await sharp(file)
      .resize(600)
      .extract({ width: 600, height: 870, left: 0, top: 0 })
      .jpeg({ quality: 92 })
      .toFile(path.join(dest, "sm-" + c.src));
  }
  const first = groups.keys().next().value;
  if (first) {
    const inputs = await Promise.all(
      cards
        .filter((c) => c.key === first)
        .map(async (c, i) => ({
          input: await sharp(path.join(dest, "sm-" + c.src))
            .resize(360)
            .png()
            .toBuffer(),
          left: i * 368,
          top: 0,
        })),
    );
    await sharp({
      create: { width: 1832, height: 522, channels: 3, background: "#e2ded6" },
    })
      .composite(inputs)
      .jpeg({ quality: 94 })
      .toFile(path.join(dest, "compare.jpg"));
  }
  const html = `<!doctype html><html lang="ko"><meta charset="utf-8"><meta name=viewport content="width=device-width,initial-scale=1"><title>이룸스튜디오 · 뮬 디자인 비교</title>
<style>
*{box-sizing:border-box}body{margin:auto;padding:32px 3vw;max-width:1960px;background:#f6f5f1;color:#212128;font:16px/1.55 'Malgun Gothic',sans-serif;letter-spacing:-.035em;word-break:keep-all}
h1{margin:6px 0;font-size:clamp(26px,3vw,42px);letter-spacing:-.055em}
small{color:#635645;font-weight:bold;letter-spacing:.04em}
nav{display:flex;gap:6px;flex-wrap:wrap;margin:24px 0}
button{cursor:pointer;color:inherit;background:transparent;border:0;padding:0;font:inherit;text-align:left}
nav button,dialog button{padding:8px 16px;border:1px solid #ccc8be;border-radius:24px;font-weight:700}
nav button[aria-pressed=true],dialog button{background:#24242a;color:white;border-color:#24242a}
section:not([hidden]){display:grid;grid-template-columns:repeat(5,1fr);gap:1.2vw}
section button{align-self:start;display:grid;gap:12px;font-size:15px}
strong{font-size:19px;display:flex;justify-content:space-between}strong:after{content:"↗";color:#746954}
img{width:100%;display:block}section img{box-shadow:0 2px 8px #0001}section button:hover img{outline:3px solid #544ae0}
dialog{border:none;padding:0;width:min(96vw,700px);max-height:94dvh;overscroll-behavior:contain}
dialog::backdrop{background:#100e17cc}header{background:white;position:sticky;top:0;padding:15px;display:flex;align-items:center;gap:16px;font-weight:700}header button{flex-shrink:0}
@media(max-width:1050px){section:not([hidden]){grid-template-columns:repeat(2,1fr);gap:32px 14px}}
@media(max-width:590px){section:not([hidden]){grid-template-columns:1fr}nav button{padding:6px 12px}header{font-size:14px}}
</style>
<small>이룸스튜디오　/　뮬 V3　·　미발행</small><h1>지점별 디자인 비교</h1>시안을 누르면 도면과 사진, 시설 안내까지 볼 수 있어요.
<nav>${[...groups].map(([key, name]) => '<button data-key="' + key + '">' + escape(name) + "</button>").join("")}</nav>
${[...groups.keys()]
  .map(
    (key) =>
      '<section hidden id="' +
      key +
      '">' +
      cards
        .filter((c) => c.key === key)
        .map(
          (c) =>
            '<button data-file="' +
            c.src +
            '"><strong>0' +
            c.number +
            "　" +
            names[c.number - 1] +
            '</strong><img alt="" src="sm-' +
            c.src +
            '"><span>' +
            escape(c.title) +
            "</span></button>",
        )
        .join("") +
      "</section>",
  )
  .join("")}
<dialog><header><span></span><button>닫기</button></header><img alt="게시물 전체 시안"></dialog>
<script>
const dialog=document.querySelector("dialog");
function show(){
const key=document.getElementById(location.hash.slice(1))?.id||document.querySelector('section')?.id;
document.querySelectorAll('section').forEach(s=>s.hidden=s.id!==key);
document.querySelectorAll("nav button").forEach(b=>b.setAttribute('aria-pressed',b.dataset.key===key))}
document.querySelectorAll("nav button").forEach(b=>b.onclick=()=>{history.replaceState(null,'','#'+b.dataset.key);show()});show();
document.querySelectorAll("section button").forEach(b=>b.onclick=()=>{
dialog.querySelector("span").textContent=b.querySelector("span").textContent;
dialog.querySelector("img").src=b.dataset.file;dialog.showModal();dialog.scrollTop=0});
dialog.querySelector("button").onclick=()=>dialog.close();
</script></html>`;
  fs.writeFileSync(path.join(dest, "index.html"), html);
}
review().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
