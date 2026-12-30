module.exports = function art(
  theme,
  outdoor,
  { total, free, condition, duration, monthly },
) {
  if (theme === "forest")
    return '<img class="cover" src="data:image/jpeg;base64,' + outdoor + '">';
  if (theme === "ticket" && free)
    return (
      '<div class="total special"><div>' +
      condition +
      "</div><b>" +
      free +
      "</b><div>+ " +
      duration +
      " " +
      monthly +
      "</div></div>"
    );
  if (theme === "ticket")
    return (
      '<div class="total"><div>새학기 12개월 계약 시 총</div><b>' +
      total +
      "<span>만 원 할인</span></b></div>"
    );
  if (theme === "wave")
    return (
      '<svg class="eq" viewBox="0 0 240 160">' +
      [
        18, 39, 62, 30, 58, 104, 74, 40, 95, 150, 114, 59, 36, 71, 102, 79, 41,
        25, 44, 17,
      ]
        .map(
          (h, i) =>
            '<rect x="' +
            i * 12 +
            '" y="' +
            (80 - h / 2) +
            '" width="8" rx="4" height="' +
            h +
            '"/>',
        )
        .join("") +
      "</svg>"
    );
  const reel = (x) =>
    '<circle cx="' +
    x +
    '" cy="69" r="23" fill="#221a40" stroke="#fffaf4" stroke-width="9" stroke-dasharray="7 5"/>';
  return (
    '<svg class="cassette" viewBox="0 0 240 150"><rect x="3" y="3" width="234" height="144" rx="13" fill="#c3afff" stroke="#161329" stroke-width="6"/><rect x="15" y="14" width="210" height="96" rx="8" fill="#fffaf4"/><path stroke="#fc704f" stroke-width="11" d="M15 62h210"/><path stroke="#f8b633" stroke-width="11" d="M15 73h210"/><rect x="37" y="36" width="166" height="65" rx="32" fill="#211a39"/>' +
    reel(70) +
    reel(170) +
    '<path stroke="#c3afff" stroke-width="12" d="M106 69h28"/><path fill="#8973cf" d="M35 143l12-26h146l12 26"/><circle cx="70" cy="132" r="6"/><circle cx="170" cy="132" r="6"/></svg>'
  );
};
