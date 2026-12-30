const fs = require("node:fs");
const path = require("node:path");

const discount = require("./discount.cjs");

function titlesFor([id, key], rooms) {
  const offer = discount(id).title;
  if (!rooms.length) return [];
  const vacancy = "공실 " + rooms.length + "개";
  const rates = rooms.map((r) => r.price);
  const min = Math.min(...rates);
  const price = rates.every((p) => Number.isFinite(p) && p > 0)
    ? "월 " + min / 10000 + "만원" + (Math.max(...rates) > min ? "부터" : "")
    : "월 이용료 문의";
  const photos = rooms.every((r) => r.images?.length)
    ? "공실 사진과 배치도"
    : "공실 배치도";
  const area =
    rooms.length === 1 && rooms[0].area > 0 ? rooms[0].area + "㎡ " : "";
  const options = {
    mokdong: [
      `목동역 1분 관악기 입주 가능 연습실 · ${vacancy} · ${price}`,
      `목동 관악기 연습실 ${price} · ${vacancy} · ${photos}`,
      `관악기 입주 가능 · 목동역 개인연습실 ${vacancy} · ${price}`,
      `목동역 ${area}음악작업실 ${vacancy} · ${price} · 관악기 가능`,
      `이룸스튜디오 목동점 ${vacancy} · 관악기 연습실 ${price}`,
    ],
    samsung: [
      `강남 삼성중앙역 4분 개인연습실 · ${price} · ${vacancy}`,
      `${price} 강남 음악작업실 · 삼성중앙역 ${vacancy}`,
      `삼성동 개인연습실 ${vacancy} · ${price} · ${photos}`,
      `삼성중앙역 이중 방음 작업실 · ${vacancy} · ${price}`,
      `이룸스튜디오 삼성점 ${vacancy} · 강남 음악연습실 ${price}`,
    ],
    hongdae: [
      `홍대입구역 6분 개인작업실 · ${vacancy} · ${price}`,
      `${price} 홍대 음악연습실 · ${vacancy} · ${photos}`,
      `홍대입구역 개인연습실 ${vacancy} · ${price} · 개별 냉난방`,
      `홍대 음악작업실 ${vacancy} · ${price} · 레슨 추가 요금 없음`,
      `이룸스튜디오 홍대점 ${vacancy} · ${price} · ${photos}`,
    ],
    incheon: [
      `인천 간석오거리역 ${area}개인연습실 · ${price} · ${vacancy}`,
      `${price} 인천 음악작업실 · 간석오거리역 5분 · ${vacancy}`,
      `간석오거리역 개인연습실 ${vacancy} · ${price} · ${photos}`,
      `인천 남동구 이중 방음 연습실 · ${area}${price} · ${vacancy}`,
      `이룸스튜디오 인천점 ${vacancy} · 간석오거리역 작업실 ${price}`,
    ],
    bongcheon: [
      `봉천역 1분 개인연습실 · ${price} · ${vacancy} · 이룸 봉천 1호점`,
      `${price} 봉천역 음악작업실 · 봉천 1호점 ${vacancy}`,
      `봉천 1호점 개인연습실 ${vacancy} · ${price} · ${photos}`,
      `봉천역 바닥 난방 연습실 · ${vacancy} · ${price} · 봉천 1호점`,
      `이룸스튜디오 봉천 1호점 ${vacancy} · 역 도보 1분 · ${price}`,
    ],
    bongcheon2: [
      `봉천 2호점 개인연습실 · ${price} · ${vacancy} · ${photos}`,
      `${price} 관악구 음악작업실 · 봉천 2호점 ${vacancy}`,
      `봉천동 이중 방음 연습실 ${vacancy} · ${price} · 이룸 봉천 2호점`,
      `봉천 2호점 음악연습실 · ${vacancy} · ${price} · 레슨 추가 요금 없음`,
      `이룸스튜디오 봉천 2호점 ${vacancy} · 봉천로 407 · ${price}`,
    ],
  };
  return options[key].map((text, i) =>
    i === 2 ? offer + " " + text : text + " " + offer,
  );
}

const designs = ["", "wave", "ticket", "forest", "tape"];
function nextIndex(dir, key) {
  const file = path.join(dir, key + ".json");
  if (!fs.existsSync(file)) return 0;
  const index = JSON.parse(fs.readFileSync(file, "utf8")).next;
  if (!Number.isInteger(index) || index < 0 || index >= designs.length)
    throw Error("제목 순번 확인 필요: " + key);
  return index;
}

// 실게시와 모의 저장은 별개 디렉터리를 사용한다. 저장 확인 후에만 순번을 교체한다.
async function rotate(dir, key, draft, save) {
  if (!draft) return;
  fs.mkdirSync(dir, { recursive: true });
  const file = path.join(dir, key + ".json"),
    lock = file + ".lock";
  const fd = fs.openSync(lock, "wx");
  try {
    const index = nextIndex(dir, key);
    if (draft.titles.length !== designs.length || !draft.titles[index])
      throw Error("제목 순번 확인 필요: " + key);
    const result = await save({
      ...draft,
      title: draft.titles[index],
      designIndex: index,
      file: draft.fileFor ? await draft.fileFor(index) : draft.file,
    });
    fs.writeFileSync(
      file + ".tmp",
      JSON.stringify({ next: (index + 1) % draft.titles.length }),
    );
    fs.renameSync(file + ".tmp", file);
    return result;
  } finally {
    fs.closeSync(fd);
    fs.unlinkSync(lock);
  }
}
module.exports = { titlesFor, rotate, nextIndex, designs };
