module.exports = function discount(id) {
  if ([9, 10, 13, 43].includes(id)) {
    const condition = "6개월 이상 계약 시";
    const free = "첫 달 무료";
    const monthly = "월 10만 원 할인";
    const duration = "6개월간";
    const note = "12개월 계약 시에도 월 할인은 6개월만 적용됩니다.";
    return {
      condition,
      free,
      monthly,
      duration,
      note,
      title:
        "[" + condition + " " + free + " + " + duration + " 월 10만원 할인]",
      lines: [condition + " " + free + " + " + duration + " " + monthly, note],
    };
  }
  const extra = 1,
    total = 12 * 5 + 3 * extra;
  return {
    extra,
    total,
    title: "[새학기 12개월 계약 시 총 " + total + "만원 할인]",
    lines: [
      "6개월 계약 시 매월 3만 원 할인 · 12개월 계약 시 매월 5만 원 할인",
      "새학기 혜택 | 12개월 계약 시 3개월간 매월 " + extra + "만 원 추가 할인",
    ],
  };
};
